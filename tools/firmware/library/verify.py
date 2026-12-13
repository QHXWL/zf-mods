#!/usr/bin/env python3
"""Check a built image (or update file) without using build.py's applier.

  verify.py --stock-eg S --image I.eg.bin
  verify.py --stock-eg S --image I.eg.bin --package Z_f_0301.bin --stream X --k8 K

Every byte of I that differs from stock must be claimed by exactly one feature record, the version string
or the CRC trailer, and no claimed byte may be missing.
"""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def fail(message):
    raise SystemExit("FAIL " + message)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stock-eg", type=Path, required=True)
    ap.add_argument("--image", type=Path, required=True)
    ap.add_argument("--package", type=Path)
    ap.add_argument("--stream", type=Path)
    ap.add_argument("--k8", type=Path)
    a = ap.parse_args()
    stock, image = a.stock_eg.read_bytes(), a.image.read_bytes()
    index = json.loads((HERE / "library.json").read_text())
    if hashlib.sha256(stock).hexdigest() != index["stock_eg_sha256"] or len(image) != len(stock):
        fail("inputs")
    if binascii.crc_hqx(image, 0):
        fail("image CRC")
    want, claimed = bytearray(stock), bytearray(len(stock))
    for entry in index["features"]:
        raw = (HERE / "features" / (entry["id"] + ".json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            fail(entry["id"] + " file hash")
        for where, length, _, ops in json.loads(raw)["records"]:
            va = int(where, 16)
            p = va - (0x40160000 if va < 0xA0000000 else 0x9FE091000)
            if any(claimed[p:p + length]):
                fail("overlap at " + where)
            claimed[p:p + length] = b"\x01" * length
            end = p + length
            for op in ops:
                if op[0] == "c":
                    want[p:p + op[2]] = stock[op[1]:op[1] + op[2]]
                    p += op[2]
                elif op[0] == "l":
                    want[p:p + len(op[1]) // 2] = bytes.fromhex(op[1])
                    p += len(op[1]) // 2
                elif op[0] == "z":
                    want[p:p + op[1]] = bytes(op[1])
                    p += op[1]
                else:
                    p += op[1]
            if p != end:
                fail("record length at " + where)
    version = image[0x14EAA8C:0x14EAA8C + 12]
    if not version.startswith(b"Ver.") or any(image[o:o + 12] != version for o in (0x4A9A5B2, 0x4B7A588)):
        fail("version strings differ")
    for o in (0x14EAA8C, 0x4A9A5B2, 0x4B7A588):
        want[o:o + 12] = version
    want[-2:] = image[-2:]
    if bytes(want) != image:
        first = next(i for i in range(len(image)) if want[i] != image[i])
        fail(f"image byte {first:#x} is not what the library describes")
    print("OK image", hashlib.sha256(image).hexdigest(), version.decode())
    if version == b"Ver." + index["reference_version"].encode():
        print("OK identical to the reference image" if hashlib.sha256(image).hexdigest() == index["reference_sha256"]
              else "NOTE differs from the reference image")
    if a.package:
        data, stream, k8 = a.package.read_bytes(), a.stream.read_bytes(), a.k8.read_bytes()
        n = len(data) - 0x260
        body = (int.from_bytes(data[0x260:], "little") ^ int.from_bytes(stream[:n], "little")).to_bytes(n, "little")
        if hashlib.sha1(body + k8).digest() != data[0x240:0x254]:
            fail("package digest")
        if body.find(image) < 0:
            fail("package does not carry this image")
        if binascii.crc_hqx(body[:-14], 0):
            fail("body CRC")
        print("OK update file", hashlib.sha256(data).hexdigest(), body[0x70:0x80].decode())


if __name__ == "__main__":
    main()
