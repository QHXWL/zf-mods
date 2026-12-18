#!/usr/bin/env python3
"""Relink checked payload objects at a new Window-2 cave layout.

The C payload objects in payload-native-r3 were compiled with GCC 13.3
(aarch64-linux-gnu, not available on every host).  Their only cave-base
references are linker relocations (ZF_CAVE_A/ZF_CAVE_B macros are unused
in the C sources), so relinking the existing objects with
aarch64-elf-ld at new .cave_a/.cave_b origins yields a payload binary
identical in code generation, relocated to the new window.  This script
produces a new payload directory (binaries + manifest) from an existing
payload directory without recompiling, and verifies section sizes are
unchanged.  Composite window map (burst-rebase-r1 cave ledger):

    burst  0x408D8000..0x408E4000  (this payload + d3/release/bridges)
    stills 0x408E4000.. (relocated, phase-1 mega pattern)
    battery 0x408E9000..0x408EC000
    H/H+   0x408EC000..0x408EE000 (planned composite)
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
from pathlib import Path

CAVE_MAX = 0x3000
ASSET_MAX = 0x4000
DEFAULTS = {
    "ZFB_PAYLOAD_VERSION": 3,
    "CONT_SUBMIT": 0x40F5AA74,
    "CONT_TEARDOWN": 0x40E68924,
    "CONT_CAP": 0x40FDB27C,
    "CONT_RATE": 0x40E51D50,
    "CONT_IMENU": 0x404F76A8,
    "CONT_LVOSD": 0x4042AD8C,
    "STOCK_FRAC8": 0x41136EA8,
    "STOCK_FRAC17": 0x41136E60,
    "TARGET_BOOT": 0x401EA530,
    "TARGET_REINIT": 0x401EA550,
    "NATIVE_RELEASE": 0x0A03E4A884,
    "STOCK_RING_FREE": 0x41018444,
    "STOCK_WRITE_ENTRY": 0x406CA9C8,
    "CONT_RELEASE_SET": 0x40FDC4BC,
}
EXTRA_ROOTS = {"slot40_burst", "slot41_burst", "release_set_adapter", "t_burst_boot",
               "t_burst_reinit", "release_commit_c20", "release_commit_c25",
               "zfb_native_icons", "zfb_boot_init"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def linker_script(cave_a: int, cave_b: int, assets: int) -> str:
    return f"""
MEMORY {{
    CAVE_A (rx) : ORIGIN = {cave_a:#x}, LENGTH = {CAVE_MAX:#x}
    CAVE_B (rx) : ORIGIN = {cave_b:#x}, LENGTH = {CAVE_MAX:#x}
    ASSETS (r) : ORIGIN = {assets:#x}, LENGTH = {ASSET_MAX:#x}
}}
SECTIONS {{
    .cave_a {cave_a:#x} : ALIGN(8) {{
        KEEP(*(.text.head))
        entry.o(.text .text.* .rodata .rodata.*)
        entry_native.o(.text .text.* .rodata .rodata.*)
        hsfc.o(.text .text.* .rodata .rodata.*)
        native_runtime.o(.text .text.* .rodata .rodata.*)
        . = ALIGN(8);
    }} > CAVE_A
    .cave_b {cave_b:#x} : ALIGN(8) {{
        nef.o(.text .text.* .rodata .rodata.*)
        *(.cave_b .cave_b.*)
        . = ALIGN(8);
    }} > CAVE_B
    .assets {assets:#x} : ALIGN(8) {{ icons.o(.rodata .rodata.*) }} > ASSETS
    .bad_rw (NOLOAD) : {{
        *(.data .data.* .bss .bss.* COMMON .got .got.* .plt .plt.* .iplt .igot.plt .rela.*)
    }}
    ASSERT(SIZEOF(.bad_rw) == 0, "writable or dynamic sections forbidden")
    /DISCARD/ : {{ *(.comment .comment.* .note.* .eh_frame* .ARM.attributes) }}
}}
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--objects-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cave-a", type=lambda x: int(x, 0), default=0x408D8000)
    parser.add_argument("--cave-b", type=lambda x: int(x, 0), default=0x408DA800)
    parser.add_argument("--assets", type=lambda x: int(x, 0), default=0x408DF000)
    parser.add_argument("--binutils-prefix", default="aarch64-elf-")
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit(f"output directory already exists: {args.out}")
    old = json.loads((args.objects_dir / "payload-manifest.json").read_text())
    args.out.mkdir(parents=True)
    for obj in ("entry.o", "entry_native.o", "hsfc.o", "nef.o", "icons.o", "native_runtime.o"):
        (args.out / obj).write_bytes((args.objects_dir / obj).read_bytes())
    ld_path = args.out / "payload.ld"
    ld_path.write_text(linker_script(args.cave_a, args.cave_b, args.assets), encoding="utf-8")
    elf = args.out / "payload.elf"
    roots = {row["symbol"] for row in old["text_hooks"]} | \
            {row["symbol"] for row in old["data_pointers"]} | EXTRA_ROOTS
    defsyms = dict(DEFAULTS)
    defsyms["ZFB_CAVE_A"] = args.cave_a
    defsyms["ZFB_CAVE_B"] = args.cave_b
    subprocess.run([f"{args.binutils_prefix}ld", "-m", "aarch64elf", "--gc-sections",
                    "--orphan-handling=error", "-T", str(ld_path),
                    *[f"--defsym={k}={v:#x}" for k, v in defsyms.items()],
                    *[f"--undefined={n}" for n in sorted(roots)],
                    "-e", "zfb_head",
                    "entry.o", "entry_native.o", "hsfc.o", "native_runtime.o", "nef.o", "icons.o",
                    "-o", str(elf)], cwd=args.out, check=True)
    binaries = {}
    for section, name, maximum in ((".cave_a", "payload-a.bin", CAVE_MAX),
                                   (".cave_b", "payload-b.bin", CAVE_MAX),
                                   (".assets", "assets.bin", ASSET_MAX)):
        output = args.out / name
        subprocess.run([f"{args.binutils_prefix}objcopy", "-O", "binary", "-j", section,
                        str(elf), str(output)], check=True)
        data = output.read_bytes()
        if name == "assets.bin":
            data += bytes(-len(data) % 8)
            output.write_bytes(data)
        if not data or len(data) > maximum or len(data) % 8:
            raise RuntimeError(f"invalid {section} size {len(data)}")
        if len(data) != old["artifacts"][name]["bytes"]:
            raise RuntimeError(f"{name} size changed on relink: {len(data)} != "
                               f"{old['artifacts'][name]['bytes']}")
        binaries[name] = data
    nm = subprocess.check_output([f"{args.binutils_prefix}nm", "-n", str(elf)], text=True)
    symbols = {parts[2]: int(parts[0], 16) for line in nm.splitlines()
               if len(parts := line.split()) == 3}
    manifest = copy.deepcopy(old)
    manifest["layout"].update({"cave_a": hex(args.cave_a), "cave_b": hex(args.cave_b),
                               "assets": hex(args.assets)})
    manifest["artifacts"] = {name: {"bytes": len(d), "sha256": sha(d)}
                             for name, d in binaries.items()}
    manifest["symbols"] = {k: hex(v) for k, v in sorted(symbols.items())}
    for row in manifest["text_hooks"] + manifest["data_pointers"]:
        row["target"] = hex(symbols[row["symbol"]])
    manifest["relink"] = {
        "from_manifest": str(args.objects_dir / "payload-manifest.json"),
        "from_sha256": sha((args.objects_dir / "payload-manifest.json").read_bytes()),
        "ld": subprocess.check_output([f"{args.binutils_prefix}ld", "--version"],
                                      text=True).splitlines()[0],
        "note": "existing GCC 13.3 objects relinked at new cave origins; no recompilation",
        "cave_a": hex(args.cave_a), "cave_b": hex(args.cave_b), "assets": hex(args.assets)}
    (args.out / "payload-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.out / "symbols.json").write_text(json.dumps(manifest["symbols"], indent=2) + "\n")
    print(json.dumps({"artifacts": manifest["artifacts"], "layout": manifest["layout"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
