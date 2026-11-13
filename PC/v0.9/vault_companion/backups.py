import json
import os
import re
import tempfile
from pathlib import Path

LIMIT = 24576


def validate(raw):
    if not isinstance(raw, str) or not 1 <= len(raw.encode('ascii')) <= LIMIT:
        raise ValueError('Backup size')
    blob = json.loads(raw)
    if not isinstance(blob, dict) or set(blob) != {'version', 'generation', 'iterations', 'salt', 'verifier', 'nonce', 'ciphertext', 'tag'} or type(blob['version']) is not int or blob['version'] != 2:
        raise ValueError('Backup format')
    for name, size in (('salt', 32), ('verifier', 64), ('nonce', 32), ('tag', 64)):
        if not isinstance(blob[name], str) or not re.fullmatch(r'[0-9a-fA-F]{' + str(size) + '}', blob[name]):
            raise ValueError('Backup header')
    if type(blob['generation']) is not int or not 1 <= blob['generation'] <= 2147483647 or type(blob['iterations']) is not int or blob['iterations'] != 4000:
        raise ValueError('Backup parameters')
    if not isinstance(blob['ciphertext'], str) or not 2 <= len(blob['ciphertext']) <= 16384 or len(blob['ciphertext']) % 2 or not re.fullmatch('[0-9a-fA-F]+', blob['ciphertext']):
        raise ValueError('Backup ciphertext')
    return raw


def read(path):
    source = Path(path)
    if source.stat().st_size > LIMIT:
        raise ValueError('Backup too large')
    return validate(source.read_text(encoding='ascii'))


def write(path, raw):
    validate(raw)
    target = Path(path)
    descriptor, name = tempfile.mkstemp(prefix='.vault-backup-', dir=target.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='ascii') as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        if Path(name).read_text(encoding='ascii') != raw:
            raise OSError('Backup verification failed')
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)
