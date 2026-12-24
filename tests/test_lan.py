"""lan_print.py and lan_cam.py with a fake printer. No real settings file is read and nothing goes over the network."""

from __future__ import annotations

import contextlib
import io
import itertools
import json
import socket
import sys
import unittest
import zipfile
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
    """In place of paho's client. `answer`: the printer's reply to the login. `report`: what it sends when it is asked."""

    def __init__(self, answer="Success", report=None):
        super().__init__(answer=answer, report=report, sent=[])
        self.username_pw_set = self.tls_set_context = self.loop_start = self.loop_stop = self.subscribe = lambda *_: None

    def __call__(self, *_, **__):       # stands for the class and for its object
        return self

    def connect(self, *_):
        self.on_connect(self, None, None, ReasonCode(PacketTypes.CONNACK, self.answer), None)

    def publish(self, _topic, payload):
        self.sent.append(json.loads(payload))
        if self.report:
            self.on_message(self, None, SimpleNamespace(payload=json.dumps({"print": self.report}).encode()))


class Printing(unittest.TestCase):
    def main(self, client: FakeClient, *args) -> tuple[int, str]:
        clock = SimpleNamespace(time=itertools.count().__next__, sleep=lambda _: None)
        blocked = mock.Mock(side_effect=AssertionError("a test must not open a connection"))
        text = io.StringIO()
        with mock.patch.multiple(lp, printer=lambda: (IP, SERIAL, CODE), pinned_context=lambda *_: None, time=clock,
                                 ImplicitFTPS=blocked), \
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
    def receive(self, data: bytes, n: int) -> bytes:
        printer, here = socket.socketpair()
        with printer, here:
            here.settimeout(5)
            printer.sendall(data)
            printer.shutdown(socket.SHUT_WR)
            return lan_cam.recv_exact(here, n)

    def test_closed_connection_ends_the_wait(self):
        self.assertEqual(b"abcd", self.receive(b"abcdef", 4))
        for data in (b"", b"abc"):
            with self.assertRaisesRegex(SystemExit, "closed the camera connection"):
                self.receive(data, 4)


if __name__ == "__main__":
    unittest.main()
