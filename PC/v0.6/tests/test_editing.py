import json
import os
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_saving as saving_tests
from vault_companion.generator import GROUPS, generate
from vault_companion.outcomes import Outcomes
from vault_companion.device import Connection
from vault_companion.protocol import ResponseTimeout, ProtocolError
from vault_app.hid import character_plan


class GeneratorTests(unittest.TestCase):
    def test_generated_values_match_layout_and_all_available_groups(self):
        for layout in ('US', 'DE'):
            for _ in range(24):
                value = generate(16, list(GROUPS), layout)
                self.assertEqual(len(value), 16)
                for name, characters in GROUPS.items():
                    if name == 'german' and layout == 'US':
                        self.assertFalse(any(c in characters for c in value))
                    else:
                        self.assertTrue(any(c in characters for c in value))
                for char in value:
                    character_plan(char, layout)

    def test_selected_groups_and_length_limits(self):
        self.assertEqual(len(generate(1, ['digits'], 'US')), 1)
        self.assertEqual(len(generate(512, ['digits'], 'US')), 512)
        self.assertTrue(generate(16, ['digits'], 'US').isdigit())
        for length, groups, layout in ((0, ['digits'], 'US'), (513, ['digits'], 'US'), (True, ['digits'], 'US'), (3, list(GROUPS), 'US'), (10, [], 'US'), (10, ['german'], 'US'), (10, ['unknown'], 'US'), (10, ['digits', 'digits'], 'US'), (10, ['digits'], 'XX')):
            with self.assertRaises(ValueError):
                generate(length, groups, layout)

    def test_failure_never_falls_back_to_predictable_output(self):
        with patch('vault_companion.generator.secrets.choice', return_value='a'):
            with self.assertRaises(RuntimeError):
                generate(16, list(GROUPS), 'US')
        with patch('vault_companion.generator.secrets.choice', side_effect=OSError('private details')):
            with self.assertRaisesRegex(RuntimeError, '^Generation failed; retry$'):
                generate(16, ['digits'], 'US')


class UpdateFlowTests(unittest.TestCase):
    setUp = saving_tests.SavingTests.setUp
    connect = saving_tests.SavingTests.connect

    def paired(self):
        bridge, connection, session = self.connect()
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        return bridge, connection, session

    def selected(self):
        bridge, connection, session = self.paired()
        connection.operation(session, 'save', saving_tests.ENTRY)
        bridge.app.entry_index = 0
        bridge.app.route('detail')
        bridge.app.action('update_pc')
        self.events.clear()
        return bridge, connection, session

    def test_update_is_verified_without_exporting_unchanged_values(self):
        bridge, connection, session = self.selected()
        connection.operation(session, 'update', {'password': 'Replacement123!'})
        self.assertEqual(self.events[-1], {'kind': 'result', 'operation': 'update', 'state': 'saved'})
        self.assertEqual([event['stage'] for event in self.events if event['kind'] == 'operation'], ['approval', 'saving'])
        payload, _, _ = bridge.app.store.open('123456')
        self.assertEqual(payload['entries'], [dict(saving_tests.ENTRY, password='Replacement123!')])
        self.assertNotIn('Replacement123!', json.dumps(self.events))
        self.assertNotIn(saving_tests.ENTRY['password'], json.dumps(self.events))
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_username_can_be_explicitly_cleared_while_password_is_kept(self):
        bridge, connection, session = self.selected()
        connection.operation(session, 'update', {'username': ''})
        self.assertEqual(bridge.app.entries[0], dict(saving_tests.ENTRY, username=''))

    def test_update_requires_physical_window(self):
        bridge, connection, session = self.paired()
        connection.operation(session, 'update', {'password': 'Replacement123!'})
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(self.events[-1]['uncertain'])
        self.assertFalse(connection.outcomes.required('TEST'))
        self.assertEqual(bridge.app.entries, [])

    def test_rejected_update_leaves_entry_and_clears_intent(self):
        bridge, connection, session = self.selected()
        bridge.approve = False
        connection.operation(session, 'update', {'password': 'Replacement123!'})
        self.assertEqual(self.events[-1]['state'], 'rejected')
        self.assertEqual(bridge.app.entries[0], saving_tests.ENTRY)
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_lost_verified_update_reply_survives_restart_until_acknowledged(self):
        bridge, connection, session = self.selected()
        original = session.request
        calls = []
        def lose_reply(kind, **fields):
            value = original(kind, **fields)
            if kind == 'auth':
                calls.append(kind)
                if len(calls) == 4:
                    raise ResponseTimeout()
            return value
        session.request = lose_reply
        with self.assertRaises(ResponseTimeout):
            connection.operation(session, 'update', {'password': 'Replacement123!'})
        self.assertTrue(Outcomes(self.store).required('TEST'))
        self.assertTrue(self.events[-1]['uncertain'])
        payload, _, _ = bridge.app.store.open('123456')
        self.assertEqual(payload['entries'][0]['password'], 'Replacement123!')
        count = len(bridge.writes)
        another = Connection(connection.device, self.events.append, pair_store=self.store)
        another.operation(session, 'save', saving_tests.ENTRY)
        self.assertEqual(len(bridge.writes), count)
        another.operation(session, 'ack', None)
        self.assertEqual(self.events[-1]['kind'], 'acknowledged')
        self.assertFalse(Outcomes(self.store).required('TEST'))

    def test_intent_record_failure_prevents_sending_credentials(self):
        bridge, connection, session = self.paired()
        count = len(bridge.writes)
        with patch.object(connection.outcomes, 'mark', side_effect=OSError('private details')):
            connection.operation(session, 'save', saving_tests.ENTRY)
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(self.events[-1]['uncertain'])
        self.assertEqual(len(bridge.writes), count)
        self.assertEqual(bridge.app.entries, [])
        self.assertNotIn('private details', str(self.events))

    def test_authenticated_begin_rejection_is_definitive_and_clears_intent(self):
        bridge, connection, session = self.paired()
        connection.operation(session, 'save', dict(saving_tests.ENTRY, password=''))
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(self.events[-1]['uncertain'])
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_generator_queries_layout_but_does_not_submit_credential(self):
        bridge, connection, session = self.paired()
        bridge.app.settings['keyboard_layout'] = 'DE'
        before = len(bridge.writes)
        connection.operation(session, 'generate', {'length': 16, 'groups': ['german']})
        event = self.events[-1]
        self.assertEqual(event['kind'], 'generated')
        self.assertEqual(event['layout'], 'DE')
        self.assertTrue(all(c in GROUPS['german'] for c in event['value']))
        self.assertEqual(len(bridge.writes), before + 1)
        self.assertEqual(bridge.app.entries, [])
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_invalid_generator_options_are_reported_without_dropping_connection(self):
        bridge, connection, session = self.paired()
        connection.operation(session, 'generate', {'length': 3, 'groups': list(GROUPS)})
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(connection.stop.is_set())
        self.assertFalse(self.events[-1]['uncertain'])

    def test_pending_record_has_no_credentials_or_pairing_key(self):
        self.store.save('TEST', {'client': '11'*16, 'key': '22'*32})
        outcomes = Outcomes(self.store)
        outcomes.mark('TEST')
        path = outcomes.path('TEST')
        self.assertEqual(path.read_text(), 'CHECK_PICO\n')
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        self.assertFalse(outcomes.required('OTHER'))
        outcomes.clear('TEST')
        self.assertFalse(outcomes.required('TEST'))


if __name__ == '__main__':
    unittest.main()
