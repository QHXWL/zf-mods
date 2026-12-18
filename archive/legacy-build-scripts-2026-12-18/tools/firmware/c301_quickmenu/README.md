# c301_quickmenu — custom-button popup preimages + Release-popup spec

Lane for the Nikon Zf C3.01 "press/hold a custom button, rotate a command
dial" Live-View popup surface. Full trace:
`zf-fw/build/zf-c301-release-20261208/quickmenu-re-r1/REPORT.md`.

## What this is / is not

- `preimage.py` — read-only checker. Verifies, on an exact EG image, the
  role catalogs (photo page 0x22A / movie page 0x23E), the role-code table
  (0x42A0FC98), the per-button bank tables (0x42A106E0 / 0x42A107B0), the
  Release-mode LV dial-popup tables and code sites (LCD builder
  0x40463E64, EVF builder 0x4049CE90), the Release i-menu sub-strip
  descriptors, and the image-area Fn builder site (owned by
  `c301_stills/quick.py`).
- `spec.py` — emits the exact patch *plan* (JSON) for extending the
  Release dial popup from 7 to 9 entries (C20/C25), plus the AF
  subject Fn-assignment plan (pages 0x255/0x315, 5 -> 7 rows: Birds +
  Airplanes). It never writes an EG.

Popup-coverage-r1 update: the resolver (`0x404EDC1C`, table
`0x42A04740`) and the dial/commit handler (`0x404ED844`, jump table
`0x42A01910`) are now traced and pinned in `preimage.py`; the AF Fn
handler (`0x40521534`) and summary (`0x4051FA34`) likewise. Applying
is still blocked: C20 needs the i-menu 9-box screen definition and a
writable icon-strip relocation; AF needs the downstream
`0x06001737` consumer traced clamp-free. See
`zf-fw/build/zf-c301-release-20261208/popup-coverage-r1/REPORT.md`.

Corrections to earlier notes: `0x6C6`/`0x6C7` are event-tab sentinel/class
values, not pages (no registry page 0x6C7 exists). The Fn role catalogs
are pages 0x22A (photo, 133 rows) and 0x23E (movie, 96 rows), not "0x6C7".

## Run

```
python3 -m tools.firmware.c301_quickmenu.spec 0x408E3000
python3 -m pytest tests/firmware/test_c301_quickmenu.py -q   # from zf-mods root
```

No QEMU, camera, or existing artifact is modified by this lane.
