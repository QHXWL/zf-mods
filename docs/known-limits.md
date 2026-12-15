# What has been tested

[Feature index](<../README.md>) · [简体中文](<known-limits.zh-CN.md>) · [Build and recovery limits](<building.md>)

**v0.2.0 is an experimental builder. No camera has confirmed discovery, update admission, installation or recovery for either output.** A failed installation can disable the camera. Keep backups and avoid relying on this build for irreplaceable footage.

## Evidence for this release

| Check | Result | What remains open |
|---|---|---|
| Stock rebuild | Both targets reproduced the independently checked reference packages. All five component CRCs passed. The four components outside the main application stayed unchanged. | Vendor authentication and camera acceptance |
| Release validation | Both targets passed 47 checks, including byte ownership, 373 direct hook targets, 107 graphics, 82 movie rows and 20 intentionally damaged bindings. | Hardware timing, sustained load and driver failures |
| Host execution | 32 quality and desqueeze combinations, 80 N-RAW mode and grade cases and 29 language pools. Pixel Shift checks cover 4, 8, 16 and 32 frames, cancellation and restart. | Actual sensor output, cold settings retention and the reported on-camera lockup |
| QEMU | Both versions booted. The four quality options and adjacent `FINE` and `1.33x` summaries were visible in the guest. [Menu](<images/v020-paired.png>) · [Picker](<images/v020-savedgrade.png>) | Physical LCD/EVF alignment, real lens behavior, audio, recording and playback |

## Before using a feature

- **Video.** Open Gate tops out at 30p. DX N-RAW 50p/60p requires 16:9. 6K 3:2 High uses a 2.5-bit-per-pixel cap. Estimated time and bitrate are targets. Check for dropped frames, audio tails, proxy playback and sensor framing on real media. Card speed and thermal limits still apply.
- **Media.** Back up the card first. A failing card can leave a write pending indefinitely. A full buffer can lose the last partial audio block. Avoid interrupting card activity. Keep the original NEFs when trying [Pixel Shift merge](<features/pixelshift.md>). Use exFAT for long `.NEFX` names.
- **Burst.** In SDR high-speed capture a saved Lossless choice records HE★. Accelerated H+ requests 12-bit RAW and disables photo flicker reduction. Check the [speed pair](<features/burst.md>) before recalling a saved slot.
- **Upgrades.** Recheck file type, desqueeze, shortcuts, Recall and My Menu after using older builds. Earlier custom settings may not migrate. Do not stack a card module on top of the same built-in feature.
- **Scope.** Top display replacement, focus spoofing, thermal override, R3D NE capture, secondary-slot video and black-level controls are outside the merged firmware. Previous module screenshots and camera reports apply only to their original builds.
