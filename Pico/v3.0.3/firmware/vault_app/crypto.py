"""Encryption runs on the Pico. SD receives authenticated ciphertext only.

Primitives retained from v1.1; no claim of protection against offline PIN guesses.
"""
import os
from vault_app.entry_options import validate_options
import json
import hashlib
import binascii
import struct
from vault_app.settings import KDF_ITERATIONS, MAX_ENTRIES, MAX_FIELD, MAX_PAYLOAD, validate

class WrongPIN(Exception):
    pass

class IntegrityError(Exception):
    pass

def sha256(data):
    return hashlib.new("sha256", data).digest()

def hmac_sha256(key, message):
    if len(key) > 64:
        key = sha256(key)
    if len(key) < 64:
        key += b"\x00" * (64 - len(key))
    inner = bytes([x ^ 0x36 for x in key])
    outer = bytes([x ^ 0x5C for x in key])
    return sha256(outer + sha256(inner + message))

def constant_time_equal(left, right):
    if len(left) != len(right):
        return False
    diff = 0
    for index in range(len(left)):
        diff |= left[index] ^ right[index]
    return diff == 0

def pbkdf2_sha256(password, salt, iterations, output_length):
    result = bytearray()
    block_number = 1
    while len(result) < output_length:
        u_value = hmac_sha256(password, salt + struct.pack(">I", block_number))
        accumulator = bytearray(u_value)
        for _ in range(iterations - 1):
            u_value = hmac_sha256(password, u_value)
            for index in range(len(accumulator)):
                accumulator[index] ^= u_value[index]
        result.extend(accumulator)
        block_number += 1
    return bytes(result[:output_length])

def random_bytes(length):
    # Fail closed. Never substitute time or random.random for cryptographic randomness.
    value = os.urandom(length)
    # Some CircuitPython documentation/types describe this binary result as str.
    # Convert byte-valued characters directly, without UTF-8 transformation.
    if isinstance(value, str):
        value = bytes([ord(char) for char in value])
    else:
        value = bytes(value)
    if len(value) != length:
        raise RuntimeError("os.urandom returned the wrong length")
    return value

def derive_keys(pin, salt, iterations):
    derived = pbkdf2_sha256(pin.encode("ascii"), salt, iterations, 64)
    return derived[:32], derived[32:]

def hex_encode(value):
    return binascii.hexlify(value).decode("ascii")

def hex_decode(value):
    return binascii.unhexlify(value.encode("ascii"))


def check_entries(entries):
    if not isinstance(entries, list) or len(entries) > MAX_ENTRIES:
        raise ValueError("ENTRIES")
    for item in entries:
        if not isinstance(item, dict) or not {"site", "username", "password"}.issubset(item) or not set(item).issubset({"site", "username", "password", "folder", "favourite", "sequence", "typing_delay", "typing_layout"}):
            raise ValueError("ENTRY")
        for field, limit in (("site", 32), ("username", MAX_FIELD), ("password", MAX_FIELD)):
            value = item[field]
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError("FIELD")
            if any(ord(c) < 32 or ord(c) == 127 for c in value):
                raise ValueError("CONTROL_CHARACTER")
        validate_options(item)
        if not item["site"].strip() or not item["password"]:
            raise ValueError("EMPTY_FIELD")
    return entries


def check_payload(value):
    if not isinstance(value, dict) or set(value) != {"entries", "settings"}:
        raise ValueError("PAYLOAD")
    check_entries(value["entries"])
    validate(value["settings"])
    return value


def check_header(blob):
    if not isinstance(blob, dict) or set(blob) != {"version", "generation", "iterations", "salt", "verifier", "nonce", "ciphertext", "tag"}:
        raise IntegrityError("HEADER")
    if type(blob["version"]) is not int or blob["version"] != 2:
        raise IntegrityError("VERSION")
    for key, lower, upper in (("generation", 1, 2147483647), ("iterations", KDF_ITERATIONS, 100000)):
        if type(blob[key]) is not int or not lower <= blob[key] <= upper:
            raise IntegrityError("PARAMETERS")
    for key, length in (("salt", 16), ("nonce", 16), ("verifier", 32), ("tag", 32)):
        if not isinstance(blob[key], str) or len(blob[key]) != length * 2:
            raise IntegrityError("HEADER")
        if len(hex_decode(blob[key])) != length:
            raise IntegrityError("HEADER")
    if not isinstance(blob["ciphertext"], str) or not 2 <= len(blob["ciphertext"]) <= 16384 or len(blob["ciphertext"]) % 2:
        raise IntegrityError("LENGTH")
    return blob


def tag_message(blob):
    return (b"pico-vault-v2" + struct.pack(">II", blob["generation"], blob["iterations"])
            + hex_decode(blob["salt"]) + hex_decode(blob["verifier"])
            + hex_decode(blob["nonce"]) + hex_decode(blob["ciphertext"]))


def new_material(pin):
    salt = random_bytes(16)
    keys = derive_keys(pin, salt, KDF_ITERATIONS)
    return {"salt": hex_encode(salt), "iterations": KDF_ITERATIONS,
            "verifier": hex_encode(hmac_sha256(keys[1], b"pico-vault-pin-check-v2"))}, keys


def unlock_keys(blob, pin):
    check_header(blob)
    keys = derive_keys(pin, hex_decode(blob["salt"]), blob["iterations"])
    expected = hmac_sha256(keys[1], b"pico-vault-pin-check-v2")
    if not constant_time_equal(expected, hex_decode(blob["verifier"])):
        raise WrongPIN()
    return keys


def seal(payload, material, keys, generation):
    import aesio
    check_payload(payload)
    plaintext = json.dumps(payload).encode("utf-8")
    if len(plaintext) > MAX_PAYLOAD:
        raise ValueError("VAULT_FULL")
    nonce = random_bytes(16)
    ciphertext = bytearray(len(plaintext))
    aesio.AES(keys[0], aesio.MODE_CTR, IV=nonce).encrypt_into(plaintext, ciphertext)
    blob = dict(material)
    blob.update({"version": 2, "generation": generation, "nonce": hex_encode(nonce),
                 "ciphertext": hex_encode(ciphertext), "tag": "00" * 32})
    check_header(blob)
    blob["tag"] = hex_encode(hmac_sha256(keys[1], tag_message(blob)))
    return blob


def unseal(blob, keys):
    import aesio
    check_header(blob)
    if not constant_time_equal(hex_decode(blob["tag"]), hmac_sha256(keys[1], tag_message(blob))):
        raise IntegrityError("AUTHENTICATION")
    ciphertext = hex_decode(blob["ciphertext"])
    plaintext = bytearray(len(ciphertext))
    aesio.AES(keys[0], aesio.MODE_CTR, IV=hex_decode(blob["nonce"])).decrypt_into(ciphertext, plaintext)
    try:
        return check_payload(json.loads(bytes(plaintext).decode("utf-8")))
    finally:
        for index in range(len(plaintext)):
            plaintext[index] = 0
        # JSON/string copies cannot be reliably zeroized in CircuitPython.


def legacy_open(meta, blob, pin):
    """Read-only v1.1 import. Never rewrites its files or failed-attempt counter."""
    import aesio
    if meta.get("version") != 1 or blob.get("version") != 1 or meta.get("iterations") != 4000:
        raise IntegrityError("LEGACY_VERSION")
    salt = hex_decode(meta["salt"])
    if len(salt) != 16:
        raise IntegrityError("LEGACY_SALT")
    keys = derive_keys(pin, salt, 4000)
    if not constant_time_equal(hex_decode(meta["verifier"]), hmac_sha256(keys[1], b"pico-vault-pin-check-v1")):
        raise WrongPIN()
    nonce = hex_decode(blob["nonce"])
    ciphertext = hex_decode(blob["ciphertext"])
    if len(nonce) != 16 or len(ciphertext) > 8192:
        raise IntegrityError("LEGACY_LENGTH")
    if not constant_time_equal(hex_decode(blob["tag"]), hmac_sha256(keys[1], b"pico-vault-v1" + nonce + ciphertext)):
        raise IntegrityError("LEGACY_AUTHENTICATION")
    plaintext = bytearray(len(ciphertext))
    aesio.AES(keys[0], aesio.MODE_CTR, IV=nonce).decrypt_into(ciphertext, plaintext)
    try:
        return check_entries(json.loads(bytes(plaintext).decode("utf-8")))
    finally:
        for index in range(len(plaintext)):
            plaintext[index] = 0
