# C3.01 battery-lane analysis helpers

Read-only, host-side scanners used to locate the stock battery HUD path in the
phase-1 EG. They never write an image.

| Tool | Use |
|---|---|
| `disa.py <EG> <start> <end>` | Linear AArch64 disassembly of a VA range. |
| `imm.py <EG> <0x…,…> [spans]` | Find instructions with one of the given immediates (mov/movk/cmp/add/ldr/str). |
| `memdisp.py <EG> <0x…,…> <ops|-> [spans]` | Find loads/stores with a given displacement (e.g. the `0x197` battery-bar byte). |
| `blscan.py <EG> <lo> <hi>` | Enumerate `bl` targets and their callers in a VA range (function boundary discovery). |

Notes:

- `EG` is a raw EG image; VA = `0x40160000 + file offset`, data VAs map with
  `0x9FE091000`.
- `memdisp.py` requires `<ops>`; pass `-` for all mnemonics.
- Displacing the *base* register is not resolved by these tools when it comes
  from a pointer load; they only resolve `movz/movk`/`adrp` style constants
  (and not in every helper). That limit is why the battery service word
  `0x0A03C96F44` is described as unreferenced only after both an immediate scan
  and a whole-image pointer search.
