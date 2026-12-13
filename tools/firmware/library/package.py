"""Nikon Zf C3.01 update file: decode with the user's key material, swap the main firmware, re-seal.

The three inputs stay with the user: the official Z_f_0301.bin, its XOR stream and the 8-byte digest
suffix.  Nothing here prints or stores key material.
"""
import binascii
import hashlib

import zflib

PACKAGE_SHA = "bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6"
PACKAGE_SIZE, BODY_SIZE, BODY_OFFSET = 107820261, 107819653, 0x260
DIGEST = slice(0x240, 0x254)
LABEL_OFFSET, STOCK_LABEL = 0x70, b"eg2110_030100.bi"
EG_AT = 0x8e0d4                     # main firmware inside the decoded body


def xor(data, stream):
    n = len(data)
    return (int.from_bytes(data, "little") ^ int.from_bytes(stream[:n], "little")).to_bytes(n, "little")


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
        zflib.require(hashlib.sha1(self.body + k8).digest() == package[DIGEST], "key material does not fit this file")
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
        digest = hashlib.sha1(body + self.k8).digest()
        return self.header + digest + tail(digest) + xor(body, self.stream)
