#!/usr/bin/env python3
"""Master Standalone Validation Suite Runner for Nikon Zf (C 3.01) Firmware Builds.

V2 checks ownership, the package seal when supplied, compiled layout, linked menus,
artwork, capture state, control flow and stack frames. Requires Capstone 5 for V2.

Earlier v1 libraries use the original four modules:
  1. validate_byte_accounting   -- single-writer bijection, commutation, CRC, .wlm safety, package seal
  2. validate_code_and_pointers -- per-row prologue/veneer/movk/jump-table target audit
  3. validate_menus_and_icons   -- 1,744 PT slots, 0x3DC EVG walk, stock CSM parity, custom PNG wbits<=11
  4. validate_isp_and_subsystems-- 8-slot EXPEED 7 crop ISP, H+ 5-opt RawAdBits, Battery 4-epilogue, Focal 92-B
"""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_byte_accounting
import validate_code_and_pointers
import validate_isp_and_subsystems
import validate_menus_and_icons


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stock-eg", type=Path, required=True)
    ap.add_argument("--candidate-eg", type=Path, required=True)
    ap.add_argument("--library", type=Path)
    ap.add_argument("--patches-json", type=Path)
    ap.add_argument("--package", type=Path)
    ap.add_argument("--stock-package", type=Path)
    ap.add_argument("--stream", type=Path)
    ap.add_argument("--k8", type=Path)
    a = ap.parse_args()

    stock = a.stock_eg.read_bytes()
    cand = a.candidate_eg.read_bytes()

    suites = [
        ("1. Byte Accounting, Single-Writer & Package Seal",
         lambda: validate_byte_accounting.validate(
             stock, cand,
             library_dir=a.library,
             patches_json=a.patches_json,
             package_path=a.package,
             stock_package_path=a.stock_package,
             stream_path=a.stream,
             k8_path=a.k8,
         )),
        ("2. Per-Row AArch64 Code, Prologues & 64-Bit Pointers",
         lambda: validate_code_and_pointers.validate(stock, cand)),
        ("3. All 1,744 Menu Pages, EVGs, Stock CSM & Custom Icons",
         lambda: validate_menus_and_icons.validate(stock, cand)),
        ("4. EXPEED 7 Crop ISP, H+ RawAdBits, Battery HUD & Focal Length",
         lambda: validate_isp_and_subsystems.validate(stock, cand)),
    ]

    # V1 allocated mutable widgets and code at different addresses. Use the
    # source compiler's code/data boundaries and linked bindings for V2.
    import json
    library = a.library or HERE.parent
    if json.loads((library / 'library.json').read_bytes()).get('schema') == 'zf-mod-library/v2':
        import validate_release
        a.library = library
        suites = [suites[0], ('2. Release layout and linked behavior',
                              lambda: validate_release.validate(stock, cand, library, deep=True))]

    total_pass, total_fail = 0, 0
    for title, fn in suites:
        print(f"=== {title} ===")
        checks, errors = fn()
        for c in checks:
            print(f"  [PASS] {c}")
        for e in errors:
            print(f"  [FAIL] {e}")
        total_pass += len(checks)
        total_fail += len(errors)

    print("=" * 72)
    if total_fail:
        print(f"VALIDATION FAILED: {total_fail} failures ({total_pass} passed)")
        sys.exit(1)
    print(f"ALL VALIDATIONS PASSED: {total_pass} checks, 0 failures")


if __name__ == "__main__":
    main()
