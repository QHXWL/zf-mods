# Mega integration tool (Zf C3.01)

`build.py` composes the four reviewed lanes on the exact phase-1 EG
`6ee5199f...d77e` and writes a new, non-overwriting EG plus the C3.01 package:

| Lane | Input identity | Notes |
|---|---|---|
| native burst + H/H+ | `3472bc61...` / `b48f3de8...` | rebuilt in-process from the pinned payload |
| per-format Tone Mode / Log | `6592bc6b...` | rebuilt with the fixed 17-row/17-event layout; `f77f4bc3` is rejected |
| still image areas | rebuilt from `c301_stills` with the cave relocated to `0x408E4000` | checks the lane's own invariants |
| runtime deadlines | session `0x401e0460 -> 0x401e7e00`, module `0x401d80bc -> 0x401e7e40` | both caves |

The only shared bytes are the text resolver `0x40338EE8`, the icon accessors
`0x40338A1C/0x40338AEC`, the Window-2 copy endpoint `0x41147D80` and the CRC
tail.  A single text dispatcher routes d3 → H/H+ → Log virtual rows
`0x7A01/0x7A02` → stills `0x9100..0x9102` → qmenu `0x401E7EBC`.

`0x0648` deliberately stays on the qmenu path: routing the stock N-Log TID
through the Log hook froze the Photo Shooting menu in QEMU.  The stock N-Log
row therefore remains `N-Log`; only the two virtual rows carry S-Log3/Log3G10.

`--no-stills-icons` keeps the native release icon hooks and does not install
the stills custom-icon dispatcher.  The stills custom icons are an optional
presentation feature; the seven Image area rows and text labels do not need
them.

```sh
python3 -B tools/firmware/mega/build.py \
  --out-dir ~/GitHub/zf-fw/build/zf-c301-release-20261208/mega-r1 \
  --no-stills-icons
```

The output directory must not exist.  The tool fails closed on any moved
preimage, unowned lane diff, overlapping Window-2 range or nonzero CRC
residue.  QEMU is not run by the builder.
