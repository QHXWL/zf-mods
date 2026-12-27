"""Nikon Zf C3.01 update file: decode with the user's key material, swap the main firmware, re-seal.

The three inputs stay with the user: the official Z_f_0301.bin, its XOR stream and the 8-byte digest
suffix.  Nothing here prints or stores key material.
"""
import argparse
import binascii
import ctypes
import ctypes.util
import hashlib
import io
import json
from pathlib import Path
import sys

_LIB_DIR = str(Path(__file__).resolve().parent)
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)
import zflib

PACKAGE_SHA = "bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6"
STOCK_BODY_SHA = "e9e009c1fd41a3ecc70e78b044c68860072a5c14543e80e57ef1615d386a1200"
PACKAGE_SIZE, BODY_SIZE, BODY_OFFSET = 107820261, 107819653, 0x260
DIGEST = slice(0x240, 0x254)
TAIL = slice(0x254, 0x260)
LABEL_OFFSET, STOCK_LABEL = 0x70, b"eg2110_030100.bi"
EG_AT = 0x8e0d4                     # main firmware inside the decoded body
KEY_PASS_STATUS = "KEY PASS"
KEY_FAIL_STATUS = "KEY FAIL"


PIECE = 1 << 22                     # large data is handled in pieces of 4 MB, so that small computers can build too


def _xor(data, stream):
    n = len(data)
    return (int.from_bytes(data, "little") ^ int.from_bytes(stream[:n], "little")).to_bytes(n, "little")


def xor(data, stream):
    if len(data) <= PIECE:
        return _xor(data, stream)
    data, stream, out = memoryview(data), memoryview(stream), io.BytesIO()
    for at in range(0, len(data), PIECE):
        out.write(_xor(data[at:at + PIECE], stream[at:at + PIECE]))
    return out.getvalue()


def digest_with(body, k8):
    """SHA-1 of the body followed by the digest suffix."""
    h = hashlib.sha1(body)
    h.update(k8)
    return h.digest()


def tail(digest):
    state, out = digest[0], bytearray()
    for index in range(32):
        state = (214013 * state + 2531011) & 0xFFFFFFFF
        if index >= 20:
            out.append((state >> 16) & 0xFF)
    return bytes(out)


class Package:
    def __init__(self, package, stream, k8):
        zflib.require(len(package) == PACKAGE_SIZE and hashlib.sha256(package).hexdigest() == PACKAGE_SHA,
                      "not the official Nikon Zf C3.01 update file")
        zflib.require(len(stream) == BODY_SIZE and len(k8) == 8, "key material has the wrong size")
        self.header, self.stream, self.k8 = package[:DIGEST.start], stream, k8
        self.body = xor(package[BODY_OFFSET:], stream)
        zflib.require(digest_with(self.body, k8) == package[DIGEST], "key material does not fit this file")
        zflib.require(hashlib.sha256(memoryview(self.body)[EG_AT:EG_AT + zflib.EG_SIZE]).hexdigest()
                      == zflib.STOCK_EG_SHA, "main firmware not where expected")
        self.eg_at = EG_AT

    def stock_eg(self):
        return self.body[self.eg_at:self.eg_at + zflib.EG_SIZE]

    def build(self, eg, version):
        zflib.require(len(eg) == zflib.EG_SIZE and binascii.crc_hqx(eg, 0) == 0, "bad firmware image")
        body = bytearray(self.body)
        body[self.eg_at:self.eg_at + zflib.EG_SIZE] = eg
        zflib.require(body[LABEL_OFFSET:LABEL_OFFSET + len(STOCK_LABEL)] == STOCK_LABEL, "directory label differs")
        label = f"eg2110_{version.replace('.', '')}.bi".encode()
        zflib.require(len(label) == len(STOCK_LABEL), "version must look like 03.01.03")
        body[LABEL_OFFSET:LABEL_OFFSET + len(label)] = label
        body[-16:-14] = binascii.crc_hqx(body[:-16], 0).to_bytes(2, "big")
        body[-14:] = bytes(14)
        body = bytes(body)
        digest = digest_with(body, self.k8)
        return self.header + digest + tail(digest) + xor(body, self.stream)


def _apple_aes256_ctr(data, key, iv):
    """AES-256-CTR with CommonCrypto, which is part of every macOS."""
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    ref, moved, out = ctypes.c_void_p(), ctypes.c_size_t(), ctypes.create_string_buffer(len(data))
    size, ptr, u32 = ctypes.c_size_t, ctypes.c_void_p, ctypes.c_uint32
    lib.CCCryptorCreateWithMode.argtypes = [u32, u32, u32, u32, ctypes.c_char_p, ctypes.c_char_p, size,
                                            ptr, size, ctypes.c_int, u32, ctypes.POINTER(ptr)]
    lib.CCCryptorUpdate.argtypes = [ptr, ctypes.c_char_p, size, ptr, size, ctypes.POINTER(size)]
    lib.CCCryptorRelease.argtypes = [ptr]
    # encrypt, CTR, AES, no padding, no tweak, default rounds, big-endian counter
    if lib.CCCryptorCreateWithMode(0, 4, 0, 0, iv, key, len(key), None, 0, 0, 2, ctypes.byref(ref)):
        raise RuntimeError("macOS could not start AES-256-CTR")
    try:
        if lib.CCCryptorUpdate(ref, data, len(data), out, len(data), ctypes.byref(moved)) or moved.value != len(data):
            raise RuntimeError("macOS AES-256-CTR failed")
        return out.raw
    finally:
        lib.CCCryptorRelease(ref)


def _cryptography_aes256_ctr(data, key, iv):
    """The Python package `cryptography`, if the user has it."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    ctr = Cipher(algorithms.AES(key), modes.CTR(iv)).encryptor()
    return ctr.update(data) + ctr.finalize()


def _openssl_names():
    """Where OpenSSL's libcrypto may be: next to Python on Windows (python.org, Store, embeddable, conda), else the system."""
    if sys.platform == "win32":
        base = Path(sys.base_prefix)
        found = [str(p) for folder in (base / "DLLs", base, base / "Library" / "bin")
                 for p in sorted(folder.glob("libcrypto*.dll"), reverse=True)]
        return found + [ctypes.util.find_library(n) for n in ("libcrypto-3-x64", "libcrypto-3", "libcrypto-1_1-x64")]
    return [ctypes.util.find_library("crypto"), "libcrypto.so.3", "libcrypto.so.1.1", "libcrypto.so"]


def _openssl_aes256_ctr(data, key, iv):
    lib = None
    for name in filter(None, _openssl_names()):
        try:
            lib = ctypes.CDLL(name)
            lib.EVP_aes_256_ctr
            break
        except (OSError, AttributeError):
            lib = None
    if lib is None:
        raise RuntimeError("OpenSSL not found")
    ptr, text, num, out_num = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)
    lib.EVP_CIPHER_CTX_new.argtypes, lib.EVP_CIPHER_CTX_new.restype = [], ptr
    lib.EVP_CIPHER_CTX_free.argtypes, lib.EVP_CIPHER_CTX_free.restype = [ptr], None
    lib.EVP_aes_256_ctr.argtypes, lib.EVP_aes_256_ctr.restype = [], ptr
    lib.EVP_EncryptInit_ex.argtypes = [ptr, ptr, ptr, text, text]
    lib.EVP_EncryptUpdate.argtypes = [ptr, ptr, out_num, text, num]
    ctx = lib.EVP_CIPHER_CTX_new()
    if not ctx:
        raise RuntimeError("OpenSSL could not start AES-256-CTR")
    try:
        if lib.EVP_EncryptInit_ex(ctx, lib.EVP_aes_256_ctr(), None, key, iv) != 1:
            raise RuntimeError("OpenSSL could not start AES-256-CTR")
        moved, buf = num(0), ctypes.create_string_buffer(len(data) + 16)
        if lib.EVP_EncryptUpdate(ctx, buf, ctypes.byref(moved), data, len(data)) != 1 or moved.value != len(data):
            raise RuntimeError("OpenSSL AES-256-CTR failed")
        return ctypes.string_at(buf, len(data))
    finally:
        lib.EVP_CIPHER_CTX_free(ctx)


def _python_aes256_ctr(data, key, iv):
    """AES-256-CTR in plain Python for computers without any of the libraries. Slow: some minutes for the update file."""
    sbox, p, q = [0] * 256, 1, 1
    while True:                                  # multiplicative inverse (p * q = 1) and the affine step
        p ^= (p << 1) ^ (0x11B if p & 0x80 else 0)
        for shift in (1, 2, 4):
            q ^= q << shift
        q &= 0xFF
        q ^= 0x09 if q & 0x80 else 0
        s = q ^ (q << 1 | q >> 7) ^ (q << 2 | q >> 6) ^ (q << 3 | q >> 5) ^ (q << 4 | q >> 4)
        sbox[p] = (s & 0xFF) ^ 0x63
        if p == 1:
            break
    sbox[0] = 0x63
    double = [(v << 1) ^ (0x11B if v & 0x80 else 0) for v in range(256)]
    t0 = [double[s] << 24 | s << 16 | s << 8 | double[s] ^ s for s in sbox]
    t1, t2, t3 = ([v >> n | (v << 32 - n) & 0xFFFFFFFF for v in t0] for n in (8, 16, 24))
    w = [int.from_bytes(key[i:i + 4], "big") for i in range(0, 32, 4)]
    rcon = 1
    for i in range(8, 60):
        v = w[-1]
        if i % 8 == 0:
            v = (v << 8 | v >> 24) & 0xFFFFFFFF
        if i % 4 == 0:
            v = sbox[v >> 24] << 24 | sbox[v >> 16 & 255] << 16 | sbox[v >> 8 & 255] << 8 | sbox[v & 255]
        if i % 8 == 0:
            v ^= rcon << 24
            rcon = double[rcon]
        w.append(w[-8] ^ v)
    rounds, (k0, k1, k2, k3) = [tuple(w[i:i + 4]) for i in range(4, 56, 4)], w[56:]
    counter, stream = int.from_bytes(iv, "big"), []
    for n in range(counter, counter + (len(data) + 15) // 16):
        n &= (1 << 128) - 1
        a, b, c, d = n >> 96 ^ w[0], n >> 64 & 0xFFFFFFFF ^ w[1], n >> 32 & 0xFFFFFFFF ^ w[2], n & 0xFFFFFFFF ^ w[3]
        for r0, r1, r2, r3 in rounds:
            a, b, c, d = (t0[a >> 24] ^ t1[b >> 16 & 255] ^ t2[c >> 8 & 255] ^ t3[d & 255] ^ r0,
                          t0[b >> 24] ^ t1[c >> 16 & 255] ^ t2[d >> 8 & 255] ^ t3[a & 255] ^ r1,
                          t0[c >> 24] ^ t1[d >> 16 & 255] ^ t2[a >> 8 & 255] ^ t3[b & 255] ^ r2,
                          t0[d >> 24] ^ t1[a >> 16 & 255] ^ t2[b >> 8 & 255] ^ t3[c & 255] ^ r3)
        stream.append(((sbox[a >> 24] << 24 | sbox[b >> 16 & 255] << 16 | sbox[c >> 8 & 255] << 8 | sbox[d & 255]) ^ k0) << 96
                      | ((sbox[b >> 24] << 24 | sbox[c >> 16 & 255] << 16 | sbox[d >> 8 & 255] << 8 | sbox[a & 255]) ^ k1) << 64
                      | ((sbox[c >> 24] << 24 | sbox[d >> 16 & 255] << 16 | sbox[a >> 8 & 255] << 8 | sbox[b & 255]) ^ k2) << 32
                      | ((sbox[d >> 24] << 24 | sbox[a >> 16 & 255] << 16 | sbox[b >> 8 & 255] << 8 | sbox[c & 255]) ^ k3))
    return xor(data, b"".join(v.to_bytes(16, "big") for v in stream))


def _aes_route():
    """The first way to compute AES-256-CTR that works on this computer."""
    for way in (_cryptography_aes256_ctr, _apple_aes256_ctr if sys.platform == "darwin" else _openssl_aes256_ctr):
        try:
            way(bytes(16), bytes(32), bytes(16))
            return way
        except (ImportError, OSError, RuntimeError):
            continue
    return _python_aes256_ctr


def _aes256_ctr_body(data, aes_key, ctr_iv):
    """AES-256-CTR body transform of Zf C 3.01: the first 32 bytes stay, the counter starts 2 blocks later.

    A wrong result cannot pass: the caller compares the decoded body with Nikon's SHA-256.
    """
    if len(data) < 32 or len(aes_key) != 32 or len(ctr_iv) != 16:
        raise ValueError("invalid AES-256-CTR input size")
    way, data, out = _aes_route(), memoryview(data), io.BytesIO()
    if way is _python_aes256_ctr and len(data) > PIECE:
        print("No AES library found. Using plain Python, this takes some minutes.", file=sys.stderr, flush=True)
    out.write(data[:32])
    for at in range(32, len(data), PIECE):
        counter = (int.from_bytes(ctr_iv, "big") + at // 16) & ((1 << 128) - 1)
        out.write(way(bytes(data[at:at + PIECE]), aes_key, counter.to_bytes(16, "big")))
    return out.getvalue()


def _decode_exact_hex(field_name, value, expected_bytes):
    if not isinstance(value, str):
        raise ValueError(f"field '{field_name}' must be a hex string")
    s = value.strip()
    if len(s) != expected_bytes * 2:
        raise ValueError(f"field '{field_name}' must be {expected_bytes * 2} hex chars ({expected_bytes} bytes)")
    try:
        return bytes.fromhex(s)
    except ValueError as exc:
        raise ValueError(f"field '{field_name}' contains invalid hex") from exc


def validate_key_entry_bytes(
    package_bytes,
    *,
    stream_bytes=None,
    k8_bytes=None,
    key_json_text=None,
    expected_package_sha=PACKAGE_SHA,
    expected_body_sha=STOCK_BODY_SHA,
    expected_eg_sha=zflib.STOCK_EG_SHA,
    eg_at=EG_AT,
    eg_size=zflib.EG_SIZE,
    expected_body_size=BODY_SIZE,
    body_out=None,
):
    """Validate one key set against package bytes without storing or logging any key.

    Returns a dict with `status` == "KEY PASS" iff every key component passes, or
    "KEY FAIL" if any one key component fails.
    """
    checks = []
    if len(package_bytes) < BODY_OFFSET or hashlib.sha256(package_bytes).hexdigest() != expected_package_sha:
        raise ValueError("stock package does not match expected Nikon Zf C 3.01 SHA-256")
    header_digest = package_bytes[DIGEST]
    header_tail = package_bytes[TAIL]
    if tail(header_digest) != header_tail:
        raise ValueError("stock package header LCG tail mismatch")
    enc_body = memoryview(package_bytes)[BODY_OFFSET:]
    if len(enc_body) != expected_body_size:
        raise ValueError("stock package body size mismatch")

    if key_json_text is not None:
        mode = "key_json"
        try:
            obj = json.loads(key_json_text)
            if not isinstance(obj, dict):
                raise ValueError("JSON root must be an object")
            aes_key = _decode_exact_hex("aes_key", obj.get("aes_key"), 32)
            ctr_iv = _decode_exact_hex("ctr_iv", obj.get("ctr_iv"), 16)
            k8 = _decode_exact_hex("digest_suffix", obj.get("digest_suffix"), 8)
        except Exception as exc:
            return {
                "status": KEY_FAIL_STATUS,
                "passed": False,
                "mode": mode,
                "cipher_key_ok": False,
                "digest_suffix_ok": False,
                "checks": [{"key_name": "key_json", "passed": False, "detail": f"KEY FAIL: {exc}"}],
            }
        try:
            plain_body = _aes256_ctr_body(enc_body, aes_key, ctr_iv)
        except Exception as exc:
            return {
                "status": KEY_FAIL_STATUS,
                "passed": False,
                "mode": mode,
                "cipher_key_ok": False,
                "digest_suffix_ok": False,
                "checks": [{"key_name": "aes_key + ctr_iv", "passed": False, "detail": f"KEY FAIL: {exc}"}],
            }
        cipher_label = "aes_key + ctr_iv"
    else:
        mode = "stream_and_k8"
        if stream_bytes is None or k8_bytes is None:
            return {
                "status": KEY_FAIL_STATUS,
                "passed": False,
                "mode": mode,
                "cipher_key_ok": False,
                "digest_suffix_ok": False,
                "checks": [{"key_name": "stream_and_k8", "passed": False, "detail": "KEY FAIL: both stream and k8 are required"}],
            }
        if len(stream_bytes) != expected_body_size or len(k8_bytes) != 8:
            return {
                "status": KEY_FAIL_STATUS,
                "passed": False,
                "mode": mode,
                "cipher_key_ok": False,
                "digest_suffix_ok": False,
                "checks": [{
                    "key_name": "stream_and_k8",
                    "passed": False,
                    "detail": f"KEY FAIL: invalid size (stream={len(stream_bytes)}, k8={len(k8_bytes)})",
                }],
            }
        k8 = k8_bytes
        plain_body = xor(enc_body, stream_bytes)
        cipher_label = "xor_stream"

    body_sha_ok = hashlib.sha256(plain_body).hexdigest() == expected_body_sha
    eg_slice = memoryview(plain_body)[eg_at:eg_at + eg_size]
    eg_sha_ok = len(eg_slice) == eg_size and hashlib.sha256(eg_slice).hexdigest() == expected_eg_sha
    body_crc_ok = len(plain_body) >= 16 and binascii.crc_hqx(memoryview(plain_body)[:-14], 0) == 0
    cipher_ok = body_sha_ok and eg_sha_ok and body_crc_ok
    checks.append({
        "key_name": cipher_label,
        "passed": cipher_ok,
        "detail": "body decode matches stock body/EG SHA-256 and body CRC-16" if cipher_ok
                  else f"KEY FAIL: {cipher_label} failed to decode stock package body",
    })

    if cipher_ok:
        computed = digest_with(plain_body, k8)
        k8_ok = (computed == header_digest) and (tail(computed) == header_tail)
        k8_detail = ("SHA-1(body || K8) and LCG tail match stock header" if k8_ok
                     else "KEY FAIL: digest_suffix (K8) mismatch against stock header SHA-1 digest")
    else:
        k8_ok = False
        k8_detail = "KEY FAIL: digest_suffix (K8) could not be verified because body decryption failed"
    checks.append({"key_name": "digest_suffix (K8)", "passed": k8_ok, "detail": k8_detail})

    passed = cipher_ok and k8_ok
    if passed and body_out is not None:
        body_out.append(plain_body)
    return {
        "status": KEY_PASS_STATUS if passed else KEY_FAIL_STATUS,
        "passed": passed,
        "mode": mode,
        "cipher_key_ok": cipher_ok,
        "digest_suffix_ok": k8_ok,
        "checks": checks,
    }


def stock_eg(package_bytes, *, key_json=None, stream=None, k8=None):
    """Decode Nikon's main firmware with the user's own keys; every key must be correct."""
    body = []
    if key_json is not None:
        report = validate_key_entry_bytes(package_bytes, key_json_text=Path(key_json).read_text(encoding="utf-8-sig"),
                                          body_out=body)
    elif stream is not None and k8 is not None:
        report = validate_key_entry_bytes(package_bytes, stream_bytes=Path(stream).read_bytes(),
                                          k8_bytes=Path(k8).read_bytes(), body_out=body)
    else:
        raise ValueError("your own keys are required: --key-json FILE, or --stream FILE with --k8 FILE")
    if not body:
        raise ValueError("; ".join(c["detail"] for c in report["checks"] if not c["passed"]))
    return body[0][EG_AT:EG_AT + zflib.EG_SIZE]


def validate_keys(package_path, *, stream_path=None, k8_path=None, key_json_paths=None):
    """Validate one or more user-supplied key sets against official stock Z_f_0301.bin.

    Outputs status `"KEY FAIL"` if any one key set or key component fails. Never logs or embeds keys.
    """
    pkg_path = Path(package_path).expanduser()
    if not pkg_path.is_file():
        raise FileNotFoundError(f"stock package not found: {pkg_path}")
    pkg_bytes = pkg_path.read_bytes()

    results = []
    for jp in (key_json_paths or []):
        p = Path(jp).expanduser()
        if not p.is_file():
            results.append({
                "status": KEY_FAIL_STATUS, "passed": False, "mode": "key_json",
                "cipher_key_ok": False, "digest_suffix_ok": False,
                "checks": [{"key_name": "key_json", "passed": False, "detail": f"KEY FAIL: file not found: {p}"}],
            })
        else:
            try:
                text = p.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError) as exc:
                results.append({
                    "status": KEY_FAIL_STATUS, "passed": False, "mode": "key_json",
                    "cipher_key_ok": False, "digest_suffix_ok": False,
                    "checks": [{"key_name": "key_json", "passed": False, "detail": f"KEY FAIL: could not read {p}: {exc}"}],
                })
            else:
                results.append(validate_key_entry_bytes(pkg_bytes, key_json_text=text))

    if stream_path is not None or k8_path is not None:
        sp = Path(stream_path).expanduser() if stream_path else None
        kp = Path(k8_path).expanduser() if k8_path else None
        if not sp or not sp.is_file() or not kp or not kp.is_file():
            results.append({
                "status": KEY_FAIL_STATUS, "passed": False, "mode": "stream_and_k8",
                "cipher_key_ok": False, "digest_suffix_ok": False,
                "checks": [{"key_name": "stream_and_k8", "passed": False, "detail": "KEY FAIL: missing --stream or --k8 file"}],
            })
        else:
            try:
                s_bytes = sp.read_bytes()
                k_bytes = kp.read_bytes()
            except OSError as exc:
                results.append({
                    "status": KEY_FAIL_STATUS, "passed": False, "mode": "stream_and_k8",
                    "cipher_key_ok": False, "digest_suffix_ok": False,
                    "checks": [{"key_name": "stream_and_k8", "passed": False, "detail": f"KEY FAIL: could not read stream/k8: {exc}"}],
                })
            else:
                results.append(validate_key_entry_bytes(pkg_bytes, stream_bytes=s_bytes, k8_bytes=k_bytes))

    if not results:
        raise ValueError("KEY FAIL: provide --key-json and/or (--stream and --k8)")

    passed_count = sum(1 for r in results if r["passed"])
    failed_count = len(results) - passed_count
    passed = failed_count == 0
    return {
        "status": KEY_PASS_STATUS if passed else KEY_FAIL_STATUS,
        "passed": passed,
        "total_checked": len(results),
        "passed_count": passed_count,
        "failed_count": failed_count,
        "results": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Zero-secret key validator for Nikon Zf C 3.01 (outputs KEY FAIL if any one key fails)."
    )
    parser.add_argument("--stock", type=Path, required=True, help="Official stock Nikon Z_f_0301.bin")
    parser.add_argument("--key-json", type=Path, action="append", default=[], help="Key JSON file (repeatable)")
    parser.add_argument("--stream", type=Path, help="107,819,653-byte XOR body stream (requires --k8)")
    parser.add_argument("--k8", type=Path, help="8-byte K8 digest suffix (requires --stream)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)
    try:
        report = validate_keys(args.stock, stream_path=args.stream, k8_path=args.k8, key_json_paths=args.key_json)
    except Exception as exc:
        print(f"KEY FAIL: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(report["status"])
        for i, res in enumerate(report["results"], 1):
            print(f"  [{i}] {res['status']} ({res['mode']})")
            for chk in res["checks"]:
                tag = "PASS" if chk["passed"] else "FAIL"
                print(f"      - [{tag}] {chk['key_name']}: {chk['detail']}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
