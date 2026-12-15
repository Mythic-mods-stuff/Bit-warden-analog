import time
import unittest

import test_pairing as pairing_tests


class PairingGuidanceTests(unittest.TestCase):
    setUp = pairing_tests.PairingTests.setUp
    exchange = pairing_tests.PairingTests.exchange
    begin_pairing = pairing_tests.PairingTests.begin_pairing

    def confirm(self, movement, event):
        self.begin_pairing()
        self.app.input.raw = self.app.input.pressed = False
        self.app.tick(time.monotonic(), 0, None)
        self.app.tick(time.monotonic(), movement, event)

    def test_default_click_rejects_with_retry_instructions(self):
        self.confirm(0, 'click')
        self.assertEqual(self.protocol.pending['state'], 'rejected')
        self.assertIsNone(self.app.pairing.read())
        self.assertEqual(self.app.notice_return, 'companion_settings')
        self.assertIn('Turn to Approve', self.app.notice_lines)
        self.assertTrue(all(len(row) <= 20 for row in self.app.notice_lines))

    def test_turn_then_short_click_still_pairs(self):
        self.confirm(1, 'click')
        self.assertEqual(self.protocol.pending['state'], 'paired')
        self.assertIsNotNone(self.app.pairing.read())

    def test_hold_rejects_even_when_approve_selected(self):
        self.confirm(1, 'hold')
        self.assertEqual(self.protocol.pending['state'], 'rejected')
        self.assertIsNone(self.app.pairing.read())
