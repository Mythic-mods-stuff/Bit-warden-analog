import json
import builtins
from pathlib import Path
import unittest
from unittest.mock import patch
import time
import types

import test_management as management_tests
from test_updates import FIRST, SECOND
from vault_app import crypto
from vault_app.browser_config import BrowserConfig
from vault_app.generator import generate, supported_groups
from vault_app.hid import OutputPlan, plan_output, Sender
from vault_app.screens import Editor
from vault_app.settings import MAX_FIELD, MAX_PAYLOAD


class LongAndFocusTests(unittest.TestCase):
    setUp = management_tests.ManagementTests.setUp
    exchange = management_tests.ManagementTests.exchange
    paired = management_tests.ManagementTests.paired
    auth = management_tests.ManagementTests.auth
    message = management_tests.ManagementTests.message
    catalog = management_tests.ManagementTests.catalog
    begin = management_tests.ManagementTests.begin
    poll = management_tests.ManagementTests.poll

    def setUp(self):
        management_tests.ManagementTests.setUp(self)
        self.app.browser_config = BrowserConfig(str(self.root / 'browser.json'))

    def test_power_of_two_limit_fits_both_escaped_fields_and_next_does_not(self):
        self.assertEqual(MAX_FIELD, 512)
        self.assertEqual(MAX_FIELD & (MAX_FIELD - 1), 0)
        payload = {'entries': [dict(FIRST, username='ä'*MAX_FIELD, password='ä'*MAX_FIELD)], 'settings': self.app.settings}
        self.assertLessEqual(len(json.dumps(payload).encode()), MAX_PAYLOAD)
        larger = {'entries': [dict(FIRST, username='ä'*(MAX_FIELD*2), password='ä'*(MAX_FIELD*2))], 'settings': self.app.settings}
        self.assertGreater(len(json.dumps(larger).encode()), MAX_PAYLOAD)

    def test_long_fields_encrypt_roundtrip_and_metadata_remains_bounded(self):
        value = generate(MAX_FIELD, supported_groups(Editor.GROUPS, 'DE'))
        payload = {'entries': [dict(FIRST, username=value, password=value)], 'settings': self.app.settings}
        self.app.store.save(payload, self.app.material, self.app.keys)
        restored, _, _ = self.app.store.open('123456')
        self.assertEqual(restored, payload)
        self.assertNotIn(value, ''.join(p.read_text() for p in (self.root / 'vault').glob('*.json')))
        self.app.entries = restored['entries']
        _, row = self.catalog()
        self.assertEqual(len(bytes.fromhex(row['username']).decode()), MAX_FIELD)
        self.assertLess(len(self.protocol.tx), 8192)

    def test_streaming_plan_matches_legacy_without_eager_report_list(self):
        for mode in ('username', 'password', 'both'):
            for layout in ('US', 'DE'):
                plan = OutputPlan('Test123', 'Pass123!', mode, layout)
                self.assertNotIsInstance(plan, list)
                self.assertEqual(list(plan), plan_output('Test123', 'Pass123!', mode, layout))
        large = OutputPlan('a'*512, 'b'*512, 'both', 'US')
        self.assertEqual(sum(1 for _ in large), 1026)

    def test_sender_uses_circuitpython_single_argument_next(self):
        real_next = builtins.next
        def restricted_next(iterator):
            return real_next(iterator)
        for layout in ('US', 'DE'):
            for mode in ('username', 'password', 'both'):
                keyboard = types.SimpleNamespace(reports=[], release_all=lambda: None)
                keyboard.send = lambda *report: keyboard.reports.append(report)
                sender = Sender(keyboard)
                with patch('vault_app.hid.next', restricted_next, create=True):
                    sender.start(OutputPlan('Test123', 'Pass123!', mode, layout), 0)
                    now = 0
                    while sender.busy:
                        sender.tick(now)
                        now += 1
                    sender.start([], now)
                    self.assertFalse(sender.busy)
                self.assertEqual(keyboard.reports, plan_output('Test123', 'Pass123!', mode, layout))

    def test_browser_setting_defaults_off_persists_and_is_unlocked_only(self):
        self.assertFalse(self.app.browser_config.enabled())
        self.app.action('browser_focus')
        self.assertTrue(BrowserConfig(self.app.browser_config.path).enabled())
        self.app.lock()
        self.app.action('browser_focus')
        self.assertTrue(self.app.browser_config.enabled())
        Path(self.app.browser_config.path).write_text('{')
        self.assertFalse(self.app.browser_config.enabled())

    def assisted(self):
        self.app.browser_config.save(True)
        self.begin(mode='both', delay=0)
        self.protocol.decide(True)
        self.app.tick(self.app.remote_due, 0, None)
        value = self.poll()
        self.assertEqual(value['state'], 'focus')
        self.assertEqual(value['phase'], 'username')
        self.assertEqual(self.app.hw.keyboard.reports, [])
        return value

    def acknowledge(self, value):
        return self.auth('entry_focus', operation=self.operation_id, ticket=value['ticket'], phase=value['phase'])

    def complete_phase(self):
        now = time.monotonic()
        for _ in range(300):
            now += .03
            self.app.tick(now, 0, None)
            if self.app.state != 'remote_typing':
                break

    def test_assisted_combined_pauses_before_each_field_and_never_sends_tab(self):
        value = self.assisted()
        self.assertEqual(self.acknowledge(value)['state'], 'typing')
        self.complete_phase()
        reports = list(self.app.hw.keyboard.reports)
        self.assertEqual(reports, list(OutputPlan(FIRST['username'], FIRST['password'], 'username', 'US', enter=False)))
        self.assertNotIn((40,), reports)
        value = self.poll()
        self.assertEqual(value['phase'], 'password')
        self.acknowledge(value)
        self.complete_phase()
        self.assertEqual(self.poll()['state'], 'typed')
        self.assertNotIn((43,), self.app.hw.keyboard.reports)
        self.assertEqual(self.app.hw.keyboard.reports[-1], (40,))
        self.assertEqual(self.app.hw.keyboard.reports.count((40,)), 1)

    def test_absent_or_expired_helper_sends_neither_password_nor_enter(self):
        self.assisted()
        self.app.tick(time.monotonic() + 16, 0, None)
        self.assertEqual(self.app.hw.keyboard.reports, [])
        self.assertEqual(self.protocol.pending['state'], 'cancelled')

    def test_wrong_phase_ticket_and_replay_cannot_release_password(self):
        value = self.assisted()
        self.assertFalse(self.auth('entry_focus', operation=self.operation_id, ticket='00'*16, phase='username')['ok'])
        self.assertFalse(self.auth('entry_focus', operation=self.operation_id, ticket=value['ticket'], phase='password')['ok'])
        self.acknowledge(value)
        self.complete_phase()
        self.assertFalse(self.acknowledge(value)['ok'])
        self.assertNotIn((40,), self.app.hw.keyboard.reports)
        self.assertEqual(self.poll()['phase'], 'password')

    def test_cancel_after_username_is_uncertain_and_password_stays_unsent(self):
        value = self.assisted()
        self.acknowledge(value)
        self.complete_phase()
        before = list(self.app.hw.keyboard.reports)
        self.assertEqual(self.poll(cancel=True)['state'], 'uncertain')
        self.app.tick(time.monotonic() + 2, 0, None)
        self.assertEqual(self.app.hw.keyboard.reports, before)
        self.assertNotIn((40,), before)

    def test_lock_and_disconnect_during_focus_prevent_password(self):
        value = self.assisted()
        self.app.lock()
        self.assertFalse(self.acknowledge(value)['ok'])
        self.assertEqual(self.app.hw.keyboard.reports, [])

    def test_feature_off_keeps_tab_and_single_fields_do_not_need_helper(self):
        self.assertFalse(self.app.browser_config.enabled())
        self.begin(mode='both', delay=0)
        self.protocol.decide(True)
        self.app.tick(self.app.remote_due, 0, None)
        self.complete_phase()
        self.assertEqual(self.poll()['state'], 'typed')
        self.assertIn((43,), self.app.hw.keyboard.reports)
        self.app.route('main')
        self.app.browser_config.save(True)
        self.begin(mode='password', delay=0)
        self.protocol.decide(True)
        self.app.tick(self.app.remote_due, 0, None)
        self.complete_phase()
        self.assertEqual(self.poll()['state'], 'typed')


if __name__ == '__main__':
    unittest.main()
