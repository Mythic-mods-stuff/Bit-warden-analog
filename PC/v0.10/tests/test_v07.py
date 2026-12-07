import errno
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vault_companion.errors import connection_message, operation_message
from vault_companion.protocol import ERRORS


class SetupGuidanceTests(unittest.TestCase):
    def permission(self, members, active):
        with patch('pwd.getpwuid', return_value=SimpleNamespace(pw_name='tester', pw_gid=1000)), patch('grp.getgrnam', return_value=SimpleNamespace(gr_gid=984, gr_mem=members)), patch('os.getgroups', return_value=active), patch('os.getegid', return_value=1000):
            return connection_message(PermissionError(errno.EACCES, 'private-value'), 'opening')

    def test_configured_group_requires_desktop_logout(self):
        message = self.permission(['tester'], [1000])
        self.assertIn('old groups', message)
        self.assertIn('Log out of the desktop completely', message)
        self.assertIn('Replugging alone', message)
        self.assertNotIn('private-value', message)

    def test_missing_membership_explains_setup(self):
        message = self.permission([], [1000])
        self.assertIn('add your account to uucp', message)
        self.assertIn('check-setup.sh', message)
        self.assertIn('Do not run', message)

    def test_effective_membership_does_not_claim_logout_will_fix_acl(self):
        message = self.permission(['tester'], [1000, 984])
        self.assertIn('device permissions', message)
        self.assertNotIn('old groups', message)

    def test_missing_uucp_uses_generic_guidance(self):
        with patch('grp.getgrnam', side_effect=KeyError):
            message = connection_message(PermissionError(errno.EACCES, 'private-value'), 'opening')
        self.assertIn('distribution', message)
        self.assertNotIn('private-value', message)

    def test_pairing_rejection_and_expiry_are_distinct(self):
        rejected = operation_message('pair', 'rejected')
        self.assertIn('turn to Approve', rejected)
        self.assertIn('short-click', rejected)
        self.assertIn('Holding rejects', rejected)
        self.assertNotIn('saved or deleted', rejected)
        self.assertIn('expired', operation_message('pair', 'cancelled'))
        self.assertIn('closed or expired', ERRORS['PAIRING_CLOSED'])
        self.assertIn('Vault entries and PIN are preserved', ERRORS['ALREADY_PAIRED'])
