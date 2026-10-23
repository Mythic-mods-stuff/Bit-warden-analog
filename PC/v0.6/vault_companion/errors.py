import errno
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


def connection_message(exception, phase):
    if isinstance(exception, LocalDataError):
        return str(exception)
    code = getattr(exception, 'errno', None)
    if phase == 'local':
        return local_message(exception)
    if isinstance(exception, PermissionError) or code in (errno.EACCES, errno.EPERM):
        return 'Serial access denied. Check device permissions and your uucp group.'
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
    if state == 'rejected':
        return 'Rejected on the Pico. Nothing was typed.' if kind == 'type' else 'Rejected on the Pico. Nothing was saved or deleted.'
    if state == 'cancelled':
        return 'Typing cancelled. Check the focused application before retrying.' if kind == 'type' else 'Request cancelled. Check the Pico if approval had already started.'
    if state == 'uncertain':
        return 'Typing outcome unknown. Check the focused application and Pico before retrying.' if kind == 'type' else 'Storage outcome unknown. Reboot and check the Pico before retrying.'
    if kind == 'pair' and state == 'failed':
        return 'Pairing could not be saved on the Pico. Check its internal storage before pairing again.'
    return 'Not completed. Check the Pico.'
