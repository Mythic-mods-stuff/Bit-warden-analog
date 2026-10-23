from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from vault_companion.ui import CompanionApplication, GLib, Gtk, MainWindow
    GTK_READY = Gtk.init_check()
except (ImportError, ValueError):
    GTK_READY = False


@unittest.skipUnless(GTK_READY, 'GTK 4/display unavailable')
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = CompanionApplication(demo=True)
        cls.application.register(None)

    @classmethod
    def tearDownClass(cls):
        cls.application.quit()

    def setUp(self):
        self.window = None

    def tearDown(self):
        if self.window is not None:
            self.window.on_close()
            self.window.destroy()

    def test_demo_opens_no_serial_connection_and_updates_simulated_label(self):
        with patch('vault_companion.ui.Connection', side_effect=AssertionError('must not connect')):
            self.window = MainWindow(self.application, demo=True)
            self.assertEqual(self.window.fields['vault'].get_text(), 'Locked')
            self.window.toggle_connection()
            self.assertEqual(self.window.fields['vault'].get_text(), 'Unlocked')
            self.assertIsNone(self.window.connection)

    def test_empty_discovery_disables_connect(self):
        with patch('vault_companion.ui.discover', return_value=[]):
            self.window = MainWindow(self.application)
            self.assertFalse(self.window.connect_button.get_sensitive())
            self.assertEqual(self.window.fields['vault'].get_text(), 'Unknown')

    def test_waiting_replaces_stale_unlocked_status(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        self.window.receive(0, {'kind': 'waiting', 'message': 'Waiting for the Pico.'})
        self.assertEqual(self.window.fields['vault'].get_text(), 'Unknown')
        self.assertEqual(self.window.fields['checked'].get_text(), 'Waiting for reply')

    def test_events_from_old_connections_are_ignored(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.generation = 2
        self.window.receive(1, {'kind': 'status', 'vault': 'unlocked'})
        self.assertEqual(self.window.fields['vault'].get_text(), 'Locked')

    def test_closed_connection_clears_firmware_and_status(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.1', 'mode': 'normal'})
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        with patch('vault_companion.ui.discover', return_value=[]):
            self.window.receive(0, {'kind': 'closed'})
        self.assertEqual(self.window.fields['vault'].get_text(), 'Unknown')
        self.assertEqual(self.window.fields['firmware'].get_text(), '—')

    def test_worker_updates_widgets_through_main_loop(self):
        from test_protocol import Bridge
        from vault_companion.device import Connection, Device
        bridge = Bridge()
        bridge.unlocked = True
        devices = [Device('/dev/fake', 'TEST', 'Pico')]
        def connect(device, emit):
            return Connection(device, emit, opener=lambda path: bridge)
        worker = None
        with patch('vault_companion.ui.discover', return_value=devices), \
             patch('vault_companion.ui.Connection', side_effect=connect):
            self.window = MainWindow(self.application)
            self.window.toggle_connection()
            worker = self.window.connection
            try:
                deadline = time.monotonic() + 2
                context = GLib.MainContext.default()
                while time.monotonic() < deadline and self.window.fields['vault'].get_text() != 'Unlocked':
                    while context.pending():
                        context.iteration(False)
                    time.sleep(.002)
                self.assertEqual(self.window.fields['vault'].get_text(), 'Unlocked')
                self.assertEqual(self.window.fields['firmware'].get_text(), '2.1')
            finally:
                self.window.disconnect()
                worker.thread.join(1)
            self.assertTrue(bridge.closed)


if __name__ == '__main__':
    unittest.main()
