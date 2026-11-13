import json
import os
from pathlib import Path
import socket
import stat
import struct
import threading
import time
import uuid


class FocusError(Exception):
    pass


def bridge_path():
    return Path.home() / '.config' / 'pico-vault-companion' / 'focus-runtime' / 'firefox.sock'


class FocusBridge:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else bridge_path()
        self.server = None
        self.client = None
        self.buffer = b''
        self.operation = None
        self.lock = threading.Lock()

    def start(self):
        if self.server is not None:
            return
        parent = self.path.parent
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if parent.is_symlink() or parent.stat().st_uid != os.getuid():
            raise FocusError('Unsafe Firefox helper directory')
        os.chmod(parent, 0o700)
        if os.path.lexists(self.path):
            info = self.path.lstat()
            if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
                raise FocusError('Unsafe Firefox helper socket')
            probe = socket.socket(socket.AF_UNIX)
            try:
                probe.connect(str(self.path))
            except ConnectionRefusedError:
                self.path.unlink()
            else:
                raise FocusError('Another companion owns Firefox assistance')
            finally:
                probe.close()
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(str(self.path))
        os.chmod(self.path, 0o600)
        self.server.listen(1)
        self.server.settimeout(3)

    def request(self, command, operation, lengths=None):
        if command not in ('username', 'password', 'check', 'finish'):
            raise FocusError('Invalid Firefox helper command')
        with self.lock:
            try:
                self.start()
                if self.client is None:
                    self.client, _ = self.server.accept()
                    _, uid, _ = struct.unpack('3i', self.client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize('3i')))
                    if uid != os.getuid():
                        raise FocusError('Firefox helper owner mismatch')
                    self.client.settimeout(3)
                identifier = uuid.uuid4().hex
                request = {'id': identifier, 'command': command, 'operation': operation, 'lengths': lengths}
                self.client.sendall(json.dumps(request).encode('ascii') + b'\n')
                deadline = time.monotonic() + 3
                while b'\n' not in self.buffer:
                    if time.monotonic() >= deadline:
                        raise FocusError('Firefox helper timed out')
                    chunk = self.client.recv(1024)
                    if not chunk:
                        raise FocusError('Firefox helper disconnected')
                    self.buffer += chunk
                    if len(self.buffer) > 2048:
                        raise FocusError('Invalid Firefox helper reply')
                raw, self.buffer = self.buffer.split(b'\n', 1)
                reply = json.loads(raw)
                if set(reply) != {'id', 'ok'} or reply['id'] != identifier or reply['ok'] is not True:
                    raise FocusError('Firefox could not confirm the intended field')
                self.operation = operation if command != 'finish' else None
                return True
            except Exception as exc:
                self.drop_client()
                if isinstance(exc, FocusError):
                    raise
                raise FocusError('Firefox helper unavailable. Install/load it and focus the username field.') from None

    def drop_client(self):
        if self.client is not None:
            self.client.close()
        self.client = None
        self.buffer = b''
        self.operation = None

    def close(self):
        with self.lock:
            self.drop_client()
            if self.server is not None:
                self.server.close()
                self.server = None
                self.path.unlink(missing_ok=True)
