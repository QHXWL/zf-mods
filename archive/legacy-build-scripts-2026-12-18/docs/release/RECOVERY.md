# Recovery and disabling

This toolkit produces research candidates and a module card layout. Local
integrity checks, emulator runs, update-menu admission, and successful
installation are separate events. Nothing in this release is certified for
installation on a camera. The default full-route candidate (package
`88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa`, EG
`da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680`) passed
offline verification and a hash-bound emulator boot gate; camera
admission, installation, hardware persistence, and physical recording
remain separate, unproven steps (see [Known limits](KNOWN-LIMITS.md)).

## Before changing a card or camera

- Keep your original stock C 3.01 package and confirm its SHA-256:
  `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`.
- Keep a backup of the card's existing `FENESTRA` directory and settings
  files. Do not publish card contents or device data.
- Record the installed firmware version and the SHA-256 of every candidate
  and module you use.
- Use reliable power and a known-good exFAT card. Keep unrelated card
  directories unchanged.
- Do not use a forced or service-mode update to bypass normal version
  admission.

## Disable a module and return to stock module behaviour

1. Power off normally when possible.
2. Mount the card on a computer and preserve any diagnostics or settings
   you need.
3. Disable the module through its own Fenestra control, or move its `.wlm`
   file out of `FENESTRA` on the computer.
4. Remove AppleDouble files (`._*`), sync, and eject.
5. Power-cycle and check the relevant native menu and function.

The four-module card contains only `demo-zf`, `hello-zf`, `zf-battery`,
and `zf-topscreen`, plus the checked `STARTUP-ZF.0` configuration. The
battery and top-screen entries are Fenestra modules, not firmware features.
The default firmware candidate separately carries a composed battery-HUD
stage; removing the card modules does not remove firmware stages, and
removing firmware requires the stock-restore path below.

## Firmware stock restore

The release build and card-staging steps do not install firmware. If a
separate, explicitly authorised update has taken place, restore the exact
stock C 3.01 package through Nikon's normal update path only when the
installed version and updater permit it. A same-version updater may reject
stock restoration; do not bypass that check. If normal restoration is
unavailable, stop and use a model-specific recovery plan instead of
repeated update attempts.

Before any separately authorised experimental update, a recovery plan must
include a known-good stock package, reliable power, a known-good card, and
a procedure that does not depend on the modified runtime. A debug
connection is not a recovery console after a failed flash.

## RAW-video precaution

Switch **Video file type** away from an experimental RAW mode before
returning to firmware that does not support that mode. Otherwise a
persisted unsupported file type can be restored during Live View
initialisation. The same applies to persisted experimental still-area,
burst-mode and depth selections from the final candidate's composed
stages: return them to stock-supported values before restoring stock
firmware.

## If something goes wrong

- Preserve the exact artifact hashes, the installed version, screen text,
  logs, and the steps that led to the failure.
- Stop repeating the same operation after a crash, hang, or contradictory
  result. (A 235 s menu-unresponsive observation was recorded on the
  superseded predecessor lineage; the boot-gate session on this EG was
  not an endurance run, so no endurance claim is made for this hash.)
- For a module fault, remove AppleDouble files and disable the implicated
  module from a computer.
- Never treat an emulator run as proof of encoded-video recording, sensor
  timing, storage bandwidth, camera update admission, or flash safety.
