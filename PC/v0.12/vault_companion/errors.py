import errno
import os
from serial import SerialException, SerialTimeoutException


class LocalDataError(Exception):
    pass


def local_message(exception):
    code = getattr(exception, 'errno', None)
    if code in (errno.EACCES, errno.EPERM):
        return 'Cannot access local pairing/action records. Check their permissions.'
    if code == errno.ENOSPC:
        return 'The PC disk is full. Local pairing/action records could not be saved.'
    if code == errno.EROFS:
        return 'The PC storage is read-only. Local pairing/action records could not be saved.'
    return 'Local pairing/action records could not be verified. Check the PC storage and permissions.'


def serial_permission_message():
    try:
        import grp
        import pwd
        account = pwd.getpwuid(os.getuid())
        group = grp.getgrnam('uucp')
        if group.gr_gid not in os.getgroups() and group.gr_gid != os.getegid():
            if account.pw_name in group.gr_mem or account.pw_gid == group.gr_gid:
                return 'Serial access denied. Your account is in uucp, but this session has the old groups. Log out of the desktop completely and log back in, then reopen the companion. Replugging alone does not activate group membership.'
            return 'Serial access denied. On Arch/Omarchy add your account to uucp, then log out of the desktop completely and log back in. See docs/setup.md or run ./check-setup.sh. Do not run the companion as root.'
    except (ImportError, KeyError, OSError):
        pass
    return 'Serial access denied. Check the serial device permissions and your distribution serial-access group. See docs/setup.md or run ./check-setup.sh. Do not run the companion as root.'


def connection_message(exception, phase):
    if isinstance(exception, LocalDataError):
        return str(exception)
    code = getattr(exception, 'errno', None)
    if phase == 'local':
        return local_message(exception)
    if isinstance(exception, PermissionError) or code in (errno.EACCES, errno.EPERM):
        return serial_permission_message()
    if isinstance(exception, SerialTimeoutException):
        return 'USB write timed out. Check the cable and reconnect the Pico.'
    if isinstance(exception, FileNotFoundError) or code == errno.ENOENT:
        return 'The selected USB port disappeared. Refresh devices and reconnect.'
    if code == errno.EBUSY:
        return 'The USB port is busy. Close other serial apps and reconnect.'
    if isinstance(exception, SerialException) or code in (errno.EIO, errno.ENODEV, errno.EPIPE):
        return 'USB serial communication failed. Check the cable and reconnect.'
    if isinstance(exception, MemoryError):
        return 'The companion ran out of memory. Close it and restart.'
    return 'An internal companion error stopped the connection. Restart the app; no action will retry automatically.'


def operation_message(kind, state):
    if kind == 'pair' and state == 'rejected':
        return 'Pairing rejected on the Pico. Reject is selected first. Reopen Pair computer, pair again, compare codes, turn to Approve, then short-click. Holding rejects.'
    if kind == 'pair' and state == 'cancelled':
        return 'Pairing cancelled or expired. Reopen Pair computer on the unlocked Pico, then click Pair here again.'
    if state == 'rejected':
        return 'Rejected on the Pico. Nothing was typed.' if kind == 'type' else 'Rejected on the Pico. Nothing was saved or deleted.'
    if state == 'cancelled':
        return 'Typing cancelled. Check the focused application before retrying.' if kind == 'type' else 'Request cancelled. Check the Pico if approval had already started.'
    if state == 'uncertain':
        return 'Typing outcome unknown. Check the focused application and Pico before retrying.' if kind == 'type' else 'Storage outcome unknown. Reboot and check the Pico before retrying.'
    if kind == 'pair' and state == 'failed':
        return 'Pairing could not be saved on the Pico. Check its internal storage before pairing again.'
    return 'Not completed. Check the Pico.'
