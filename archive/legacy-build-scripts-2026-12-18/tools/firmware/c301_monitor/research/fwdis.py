#!/usr/bin/env python3
"""Scratch disassembler for the native-raw-r10 EG (VA = file off + 0x40160000)."""
import sys, struct
import capstone

EG = "~/GitHub/zf-fw/build/zf-c301-release-20261208/firmware-native-raw-grade-r10/zf-final-merged.eg.bin"
B = 0x40160000
img = open(EG, "rb").read()
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = False

def dis(va, n, mark=()):
    off = va - B
    for ins in md.disasm(img[off:off + 4 * n], va):
        tag = " <<<" if ins.address in mark else ""
        print(f"{ins.address:#010x}: {ins.bytes.hex():8s} {ins.mnemonic:8s} {ins.op_str}{tag}")

def hexdump(va, n):
    off = va - B
    for i in range(0, n, 16):
        chunk = img[off + i: off + i + 16]
        print(f"{va+i:#010x}: {chunk.hex()}")

if __name__ == "__main__":
    va = int(sys.argv[1], 16)
    n = int(sys.argv[2], 0)
    mark = {int(a, 16) for a in sys.argv[3:]}
    dis(va, n, mark)
