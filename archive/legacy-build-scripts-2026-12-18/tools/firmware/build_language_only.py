#!/usr/bin/env python3
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import struct

BASE = 0x40160000
STOCK = Path("~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi")
STOCK_SHA = "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError("output directory already exists")
    stock = STOCK.read_bytes()
    if len(stock) != 79144343 or sha(stock) != STOCK_SHA or binascii.crc_hqx(stock, 0):
        raise ValueError("stock EG identity/CRC mismatch")
    image = bytearray(stock)
    changes = []

    def patch(va, before, after, reason):
        off = va - BASE
        if image[off:off + len(before)] != before:
            raise ValueError(f"preimage mismatch at {va:#x}")
        image[off:off + len(after)] = after
        changes.append({"va": hex(va), "offset": off, "bytes": len(after), "reason": reason,
                        "old_sha256": sha(before), "new_sha256": sha(after)})

    patch(0x410ABF20, bytes.fromhex("f37bbfa9"), bytes.fromhex("20008052c0035fd6"),
          "accept all 29 native language codes")
    patch(0x42A21A80, struct.pack("<Q", 0x405A87A4), struct.pack("<Q", 0x405A8658),
          "use the stock show-all language page")
    for off in (0x14EAA8C, 0x4A9A5B2, 0x4B7A588):
        if image[off:off + 12] != b"Ver.03.01.00":
            raise ValueError(f"version preimage mismatch at {off:#x}")
        image[off:off + 12] = b"Ver.03.01.02"
        changes.append({"offset": off, "bytes": 12, "reason": "coherent EG 03.01.02 version",
                        "old_sha256": sha(b"Ver.03.01.00"), "new_sha256": sha(b"Ver.03.01.02")})
    owned = {i for row in changes for i in range(row["offset"], row["offset"] + row["bytes"])}
    for i, (a, b) in enumerate(zip(stock[:-2], image[:-2])):
        if a != b and i not in owned:
            raise ValueError(f"unattributed change at {i:#x}")
    crc = binascii.crc_hqx(image[:-2], 0)
    image[-2:] = crc.to_bytes(2, "big")
    if binascii.crc_hqx(image, 0):
        raise ValueError("candidate CRC failure")
    args.output_dir.mkdir(parents=True)
    target = args.output_dir / "zf-language-030102.research.eg"
    target.write_bytes(image)
    receipt = {"schema": "zf-language-only/v1", "stock_sha256": STOCK_SHA,
               "eg_sha256": sha(image), "bytes": len(image), "crc16": f"{crc:04x}", "changes": changes,
               "status": "local integrity only; no camera admission or flashing claim"}
    (args.output_dir / "language.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"eg": str(target), "sha256": sha(image)}, indent=2))


if __name__ == "__main__":
    main()
