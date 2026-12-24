"""lan_print.py and lan_cam.py with a fake printer. No real settings file is read and nothing goes over the network."""

from __future__ import annotations

import contextlib
import hashlib
import io
import itertools
import json
import socket
import struct
import sys
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.reasoncodes import ReasonCode

from common import temp_folder

import lan_cam
import lan_print as lp

IP, SERIAL, CODE = "127.0.0.1", "SERIAL_A", "11111111"
A1 = {"dev_ip": IP, "dev_name": "A1", "printer_type": "N2S"}


class SavedPrinter(unittest.TestCase):
    """printer() takes address, serial number and access code of one printer from the settings of OrcaSlicer."""

    def read(self, machines: dict, codes: dict, more: dict | None = None, after: str = ""):
        conf = temp_folder(self) / "OrcaSlicer.conf"
        conf.write_text(json.dumps({"local_machines": machines, "user_access_code": codes, **(more or {})}) + after)
        with mock.patch.object(lp, "CONF", conf):
            return lp.printer()

    def test_all_three_belong_to_the_same_printer(self):
        other = {"dev_ip": "127.0.0.2", "dev_name": "other", "printer_type": "C11"}
        for calibrated in ([], [{"dev_id": "SERIAL_B"}]):       # the calibration history names a printer too
            for machines in ({"SERIAL_B": other, SERIAL: A1}, {SERIAL: A1, "SERIAL_B": other}):
                self.assertEqual((IP, SERIAL, CODE), self.read(
                    machines, {"SERIAL_B": "22222222", SERIAL: CODE}, {"calis": calibrated}))

    def test_the_only_printer_is_taken_whatever_its_type(self):
        for kind in ("C11", ""):    # OrcaSlicer stores a printer that was added by its address without the real type
            self.assertEqual((IP, SERIAL, CODE), self.read({SERIAL: dict(A1, printer_type=kind)}, {SERIAL: CODE}))

    def test_checksum_line_of_windows_is_skipped(self):
        self.assertEqual((IP, SERIAL, CODE), self.read({SERIAL: A1}, {SERIAL: CODE}, after="\n# MD5 checksum 0123456789\n"))

    def test_what_is_missing_is_named(self):
        for machines, codes, message in (({}, {}, "0 printers saved"), ({SERIAL: A1}, {}, "no access code"),
                                         ({SERIAL: dict(A1, dev_ip="")}, {SERIAL: CODE}, "no IP address"),
                                         ({SERIAL: A1, "SERIAL_B": A1}, {}, "2 printers saved, 2 of them an A1")):
            with self.assertRaisesRegex(SystemExit, message):
                self.read(machines, codes)
        with mock.patch.object(lp, "CONF", temp_folder(self) / "none.conf"), \
                self.assertRaisesRegex(SystemExit, "not found: set .ORCA_CONF"):
            lp.printer()


class FakeClient(SimpleNamespace):
    """In place of paho's client. `answer`: the printer's reply to the login. `report`: what it sends when it is asked.
    It starts every job it gets."""

    def __init__(self, answer="Success", report=None):
        super().__init__(answer=answer, report=report, sent=[])
        self.username_pw_set = self.tls_set_context = self.loop_start = self.loop_stop = self.subscribe = lambda *_: None

    def __call__(self, *_, **__):       # stands for the class and for its object
        return self

    def connect(self, *_):
        self.on_connect(self, None, None, ReasonCode(PacketTypes.CONNACK, self.answer), None)

    def publish(self, _topic, payload):
        self.sent.append(json.loads(payload))
        if "print" in self.sent[-1]:
            self.report = {"gcode_state": "PREPARE"}
        if self.report:
            self.on_message(self, None, SimpleNamespace(payload=json.dumps({"print": self.report}).encode()))


class Printing(unittest.TestCase):
    def main(self, client: FakeClient, *args, ftps=None) -> tuple[int, str]:
        clock = SimpleNamespace(time=itertools.count().__next__, sleep=lambda _: None)
        blocked = mock.Mock(side_effect=AssertionError("a test must not open a connection"))
        text = io.StringIO()
        with mock.patch.multiple(lp, printer=lambda: (IP, SERIAL, CODE), pinned_context=lambda *_: None, time=clock,
                                 ImplicitFTPS=ftps or blocked), \
                mock.patch.object(lp.mqtt, "Client", client), mock.patch.object(socket, "create_connection", blocked), \
                mock.patch.object(sys, "argv", ["lan_print.py", *args]), contextlib.redirect_stdout(text):
            result = lp.main()
        for secret in (IP, SERIAL, CODE):
            self.assertNotIn(secret, text.getvalue())
        return result, text.getvalue()

    def sliced(self, *names: str) -> str:
        path = temp_folder(self) / "part.gcode.3mf"
        with zipfile.ZipFile(path, "w") as z:
            for name in names:
                z.writestr(name, "G28\n")
        return str(path)

    def test_status_shows_the_state(self):
        result, text = self.main(FakeClient(report={"gcode_state": "IDLE", "nozzle_temper": 25}), "--status")
        self.assertEqual(0, result)
        self.assertIn("'gcode_state': 'IDLE'", text)

    def test_no_answer_and_a_refusal_are_errors(self):
        for client, message in ((FakeClient(), "no answer from the printer"),
                                (FakeClient("Not authorized"), "refused the connection: Not authorized")):
            for args in (("--status",), (self.sliced("Metadata/plate_1.gcode"),)):      # nor is anything sent to print
                result, text = self.main(client, *args)
                self.assertEqual(1, result)
                self.assertIn(message, text)

    def test_printer_that_is_offline_is_an_error(self):
        client = FakeClient()
        client.connect = mock.Mock(side_effect=ConnectionRefusedError(111, "Connection refused"))
        with self.assertRaisesRegex(SystemExit, "cannot connect to the printer: .*refused"):
            self.main(client, "--status")

    def test_job_is_for_the_uploaded_file_and_its_sliced_plate(self):
        client, part = FakeClient(report={"gcode_state": "IDLE"}), Path(self.sliced("Metadata/plate_2.gcode"))
        ftps, uploaded = mock.MagicMock(), bytearray()
        ftps.transfercmd.return_value.sendall.side_effect = uploaded.extend
        self.assertEqual(0, self.main(client, str(part), ftps=lambda **_: ftps)[0])
        ftps.transfercmd.assert_called_once_with("STOR part.gcode.3mf")
        self.assertEqual(part.read_bytes(), uploaded)
        job, = [m["print"] for m in client.sent if "print" in m]
        expected = {"command": "project_file", "param": "Metadata/plate_2.gcode", "url": "file:///sdcard/part.gcode.3mf",
                    "md5": hashlib.md5(uploaded).hexdigest().upper(), "use_ams": False, "bed_type": "textured_plate"}
        self.assertEqual(expected, {key: job[key] for key in expected})

    def test_busy_printer_gets_no_job(self):
        client = FakeClient(report={"gcode_state": "RUNNING"})
        self.assertEqual(2, self.main(client, self.sliced("Metadata/plate_1.gcode"))[0])
        self.assertFalse([m for m in client.sent if "print" in m])

    def test_file_that_is_not_sliced_is_refused_before_connecting(self):
        client = FakeClient(report={"gcode_state": "IDLE"})
        with self.assertRaisesRegex(SystemExit, "part.gcode.3mf is not sliced"):
            self.main(client, self.sliced("Metadata/project_settings.config"))
        self.assertEqual([], client.sent)


class Camera(unittest.TestCase):
    """lan_cam.py with a printer that sends a few pieces and then hangs up."""

    def setUp(self):
        self.picture = temp_folder(self) / "cam.jpg"
        self.pins = self.picture.with_name("pins.json")
        self.printer = mock.MagicMock()
        self.printer.__enter__.return_value = self.printer
        self.printer.getpeercert.return_value = b"certificate"

    def main(self, *pieces: bytes):
        self.printer.recv.side_effect = [*pieces, b"", b""]     # b"" = hung up. A script that asks on and on gets an error
        tls = mock.Mock(wrap_socket=lambda *_, **__: self.printer)
        with mock.patch.multiple(lp, printer=lambda: (IP, SERIAL, CODE), PIN_FILE=self.pins), \
                mock.patch.object(socket, "create_connection"), \
                mock.patch.object(lan_cam.ssl, "_create_unverified_context", lambda: tls), \
                mock.patch.object(sys, "argv", ["lan_cam.py", str(self.picture)]), contextlib.redirect_stdout(io.StringIO()):
            lan_cam.main()

    def test_picture_is_saved(self):
        jpg = b"\xff\xd8 picture \xff\xd9"
        self.main(struct.pack("<IIII", len(jpg), 0, 1, 0), jpg[:5], jpg[5:])
        self.assertEqual(jpg, self.picture.read_bytes())

    def test_closed_connection_ends_the_script(self):
        for pieces in ((), (bytes(7),), (struct.pack("<IIII", 100, 0, 1, 0), b"\xff\xd8 half")):
            with self.assertRaisesRegex(SystemExit, "closed the camera connection"):
                self.main(*pieces)

    def test_changed_certificate_gets_no_access_code(self):
        self.pins.write_text(json.dumps({f"{IP}:{lan_cam.PORT}": "another certificate"}))
        with self.assertRaisesRegex(SystemExit, "certificate changed") as end:
            self.main()
        self.printer.sendall.assert_not_called()
        self.assertNotIn(IP, str(end.exception))


if __name__ == "__main__":
    unittest.main()
