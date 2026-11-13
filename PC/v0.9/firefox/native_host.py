#!/usr/bin/env python3
import json
import os
from pathlib import Path
import select
import socket
import struct
import sys
import time

EXTENSION_ID = 'pico-vault-focus@local'


def read_exact(stream, size):
    value = b''
    while len(value) < size:
        block = stream.read(size - len(value))
        if not block:
            return None
        value += block
    return value


def main():
    if len(sys.argv) < 3 or sys.argv[-1] != EXTENSION_ID:
        return 1
    path = Path.home() / '.config' / 'pico-vault-companion' / 'focus-runtime' / 'firefox.sock'
    connection = socket.socket(socket.AF_UNIX)
    for _ in range(120):
        try:
            connection.connect(str(path))
            break
        except (FileNotFoundError, ConnectionRefusedError):
            if select.select([sys.stdin.buffer], [], [], .5)[0]:
                return 0
    else:
        return 1
    try:
        buffer = b''
        while True:
            chunk = connection.recv(1024)
            if not chunk:
                return 0
            buffer += chunk
            if len(buffer) > 2048:
                return 1
            while b'\n' in buffer:
                raw, buffer = buffer.split(b'\n', 1)
                request = json.loads(raw)
                if set(request) != {'id', 'command', 'operation', 'lengths'}:
                    return 1
                body = json.dumps(request).encode('utf-8')
                sys.stdout.buffer.write(struct.pack('=I', len(body)) + body)
                sys.stdout.buffer.flush()
                prefix = read_exact(sys.stdin.buffer, 4)
                if prefix is None:
                    return 0
                size = struct.unpack('=I', prefix)[0]
                if not 1 <= size <= 2048:
                    return 1
                reply = read_exact(sys.stdin.buffer, size)
                if reply is None:
                    return 0
                value = json.loads(reply)
                if set(value) != {'id', 'ok'} or value['id'] != request['id'] or type(value['ok']) is not bool:
                    return 1
                connection.sendall(json.dumps(value).encode('ascii') + b'\n')
    except Exception:
        return 1
    finally:
        connection.close()


if __name__ == '__main__':
    raise SystemExit(main())
