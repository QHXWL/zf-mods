# Notice

zf-mods — Copyright (C) 2026 QHXWL.

Licensed under Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International
(CC BY-NC-SA 4.0, unmodified text in `LICENSE`), with the additional commercial photography
permission in `EXCEPTIONS.md`, which the licensor applies to this project.

## Credits and Upstream References

- **Fenestra (`WonderLantern/Fenestra`)**: Every `.wlm` module in `modules/` is built against the
  Fenestra SDK headers (`WonderLantern/Fenestra`, `v0.1.0-2-g67ca45f`, CC BY-NC-SA 4.0 with the
  same commercial photography permission). Those SDK headers are **not included** in this
  repository; they retain their own license and attribution.
- **`RdWing/z63patch` and `XinmiaoZhao/NikonFirmwarePatch`**: Credited for EXPEED 7 video/RAW/Log
  research references, feature concepts, and documentation structure. All source code, memory
  layouts, Fenestra EL0/EL1 state machines, and procedural icon generators in this repository are
  independently written for Nikon Zf firmware C 3.01 under CC BY-NC-SA 4.0 + `EXCEPTIONS.md`; no
  GPL/AGPL code or icon files are included.

## Repository Contents and Verification Artifacts

No rights to Nikon firmware, trademarks, or third-party materials are granted. This project is not
affiliated with, authorised, or endorsed by Nikon Corporation or by the Fenestra / WonderLantern
authors, and the Fenestra authors have not reviewed these modules.

This repository contains no Nikon firmware, no decrypted or modified firmware images, no firmware
keys, no extracted executables, and no vendor ROM icons or strings:

- The 4-byte instruction words and 8-byte pointer values in `modules/` and the payload/verification
  scripts are the minimum needed to verify that each preflight, hook, or repoint site holds the
  expected Nikon Zf C 3.01 value before any runtime patch is applied. Runtime shadow tables and
  displaced prologues are cloned in memory on the camera itself at module load time.
- All custom UI badge PNGs — `HX`/`MX`/`CX` in `modules/zf-crop/src/icons_png.h`, `C20`/`C25` in
  `modules/zf-burst/src/icons_png.h`, the 72 Open Gate / 6K / 4K N-RAW badges in
  `modules/zf-nraw/assets/`, the 9 Open Gate ProRes RAW badges in `modules/zf-prores-raw/assets/`,
  and the 4 `[S-Log3]` / `[Log3G10]` badges in `modules/zf-log/assets/` — are generated from
  scratch using pure analytic geometry (`modules/common/generate_video_icons.py`,
  `modules/zf-crop/tools/generate_icons.py`, and `modules/zf-burst/tools/generate_icons.py`) with
  zero vendor pixels.
- `modules/zf-log/` uses published mathematical transfer equations and calibrated IMX410 3x3 color
  matrices together with standard ISO-BMFF / QuickTime `udta/meta` box headers; `modules/zf-prores/`
  and `modules/zf-prores-raw/` use standard QuickTime `stsd` / `pasp` sample-entry headers;
  `modules/common/` holds minimal EXPEED 7 RAW sensor/ISP/NRMT register configuration descriptors;
  and `modules/zf-burst/src/payload/c7d5_zf.h` holds a minimal 912-byte TIFF/EXIF `0xC7D5`
  structure template required for NEF decoder compatibility.

Users supply their own camera and firmware.

## No Warranty

The software is provided **as is, without warranty of any kind**, as stated in `LICENSE`. Firmware
modules run with hardware privileges and can cause data loss, memory-card corruption, or camera
malfunction; a successful test in an emulator or on one camera body is not a guarantee of safe
operation on every camera.
