import errno
import json
import unittest
from unittest.mock import patch
from serial import SerialException, SerialTimeoutException

import test_browser as browser_tests
from vault_companion.errors import connection_message, local_message, operation_message
from vault_companion.protocol import ERRORS, ResponseTimeout


class ReliabilityTests(unittest.TestCase):
    setUp = browser_tests.BrowserFlowTests.setUp
    connect = browser_tests.BrowserFlowTests.connect
    paired_entry = browser_tests.BrowserFlowTests.paired_entry

    def test_connection_messages_distinguish_permissions_busy_removed_and_internal(self):
        self.assertIn('access denied', connection_message(PermissionError(errno.EACCES, 'secret'), 'opening'))
        self.assertIn('busy', connection_message(OSError(errno.EBUSY, 'secret'), 'opening'))
        self.assertIn('disappeared', connection_message(FileNotFoundError(errno.ENOENT, 'secret'), 'opening'))
        self.assertIn('USB serial', connection_message(SerialException('secret'), 'connected'))
        self.assertIn('timed out', connection_message(SerialTimeoutException('secret'), 'connected'))
        message = connection_message(TypeError('secret'), 'connected')
        self.assertIn('internal companion', message)
        self.assertNotIn('secret', message)
        self.assertNotIn('USB', message)

    def test_local_messages_name_pc_storage(self):
        self.assertIn('PC disk is full', local_message(OSError(errno.ENOSPC, 'secret')))
        self.assertIn('read-only', local_message(OSError(errno.EROFS, 'secret')))
        self.assertIn('local pairing/action', connection_message(PermissionError('secret'), 'local').lower())
        self.assertNotIn('secret', local_message(OSError('secret')))

    def test_results_distinguish_typing_pairing_and_storage(self):
        self.assertIn('Typing outcome', operation_message('type', 'uncertain'))
        self.assertIn('Storage outcome', operation_message('delete', 'uncertain'))
        self.assertIn('Nothing was typed', operation_message('type', 'rejected'))
        self.assertIn('Pico', operation_message('pair', 'failed'))
        self.assertIn('size limit', ERRORS['VAULT_FULL'])
        self.assertIn('memory', ERRORS['LOW_MEMORY'])
        self.assertIn('I/O', ERRORS['IO_FAILED'])

    def test_marker_permission_failure_stops_before_usb_request(self):
        bridge, connection, session, entry = self.paired_entry()
        before = len(bridge.writes)
        self.events.clear()
        with patch.object(connection.outcomes, 'mark', side_effect=PermissionError(errno.EACCES, 'private-value')):
            connection.operation(session, 'delete', entry)
        self.assertEqual(len(bridge.writes), before)
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(self.events[-1]['uncertain'])
        self.assertIn('Nothing was sent', self.events[-1]['message'])
        self.assertNotIn('private-value', json.dumps(self.events))

    def test_local_failure_after_delete_retains_uncertain_marker(self):
        bridge, connection, session, entry = self.paired_entry()
        self.events.clear()
        with patch.object(connection.outcomes, 'clear', side_effect=OSError(errno.ENOSPC, 'private-value')):
            connection.operation(session, 'delete', entry)
        self.assertEqual(bridge.app.entries, [])
        self.assertTrue(connection.outcomes.required('TEST'))
        self.assertTrue(self.events[-1]['uncertain'])
        self.assertIn('PC disk is full', self.events[-1]['message'])
        self.assertNotIn('private-value', json.dumps(self.events))

    def test_timeout_after_submission_does_not_clear_marker(self):
        bridge, connection, session, entry = self.paired_entry()
        self.events.clear()
        with patch.object(session, 'authenticated', side_effect=ResponseTimeout):
            with self.assertRaises(ResponseTimeout):
                connection.operation(session, 'delete', entry)
        self.assertTrue(connection.outcomes.required('TEST'))
        self.assertTrue(self.events[-1]['uncertain'])
        self.assertIn('did not reply', self.events[-1]['message'])

    def test_generation_failure_does_not_echo_exception(self):
        bridge, connection, session = self.connect()
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        self.events.clear()
        with patch('vault_companion.device.generate', side_effect=RuntimeError('private-value')):
            connection.operation(session, 'generate', {'length': 10, 'groups': ['lower']})
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(self.events[-1]['uncertain'])
        self.assertNotIn('private-value', json.dumps(self.events))

    def test_open_failure_names_missing_port(self):
        bridge, connection, session = self.connect()
        connection.opener = lambda path: (_ for _ in ()).throw(FileNotFoundError(errno.ENOENT, 'private-value'))
        self.events.clear()
        connection.run()
        error = next(event for event in self.events if event['kind'] == 'error')
        self.assertIn('disappeared', error['message'])
        self.assertNotIn('private-value', json.dumps(self.events))
