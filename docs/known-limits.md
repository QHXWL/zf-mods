<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known limits

These are the known limits and open questions for v0.2.0. Each feature page also lists what has been tested and what remains unknown for that feature.

## Physical camera verification

- **No v0.2.0 build has been installed on a real Nikon Zf.** Offline package verification, static and host A64 execution suites, and `zf-qemu` menu boots have passed, but update menu admission, flashing, real sensor readout, sustained card throughput, audio output, EVF rendering, heat, battery life and returning to stock have not been tested on physical hardware.
- **No real video or stills files were produced in QEMU.** The emulator stands in for the sensor and encoders (standard RAW previews render black in QEMU), so real picture quality, colour accuracy, achieved bitrates and file closure must be checked on a real camera.

## Video recording

- **Electronic VR disables YUV Open Gate.** `3840×2560` 3:2 Open Gate in H.265 8-bit, H.265 10-bit and ProRes 422 requires **electronic VR off**. With electronic VR on, the saved Open Gate menu choice can still appear selected even though Open Gate is inactive.
- **No Open Gate above 30p and no H.264 Open Gate.** All 27 new Open Gate rows are 30p, 25p and 24p only. DX 3:2 has no 50p/60p choice, and H.264 stays stock 1080p only.
- **i-menu and dial cycling in QEMU.** While all 12 ProRes RAW menu rows swept cleanly in the final Video menu QEMU run, earlier i-menu and dial cycling runs hit missed rows and a reset when crossing from DX Open Gate 24p to FX 3:2 30p under the codec model. Full dial cycling across all frame sizes should be checked carefully on a real body.
- **ProRes stop/drain behaviour.** ProRes 422 and ProRes RAW use a shared sealed-drain shutdown that waits for the storage worker to retire cleanly. If a storage worker stalls silently, the firmware intentionally retains ownership rather than forcing a corrupt release, which can block the next recording; buffer-full conditions may also drop partial audio.
- **N-RAW 6K 3:2 High buffer cap.** 6K 3:2 High is capped at 2.5 bits per pixel (instead of 3.0 bpp) to fit inside Nikon's existing frame buffer slot. Remaining-time estimates update from the nominal rate table and have not been measured against real files.
- **Playback.** Open Gate playback classification uses clip dimensions rather than the shooting menu latch, and proxy playback framing is configured for LCD/EVF, but real on-camera decode, seek, pause and exit have not been tested on v0.2.0.
- **R3D NE is not included.** N-RAW records standard `.NEV` files.

## Log curves and colour spaces

- **Per-format Tone mode selection.** S-Log3 and Log3G10 are selected inside Nikon's **Tone mode** page under **Video file type → `>`** for each supported format individually, not from a global Log row.
- **Stock VUI/colr tags.** H.265 10-bit keeps stock `1/1/1` VUI/colr values for all Log modes; S-Log3 and Log3G10 identity is carried via QuickTime `udta/meta` and Nikon NCTG metadata / Picture Control names (`S-LOG3` / `RWGLOG3G10`). How every NLE interprets those tags, and how View Assist looks on a real monitor and EVF, has not been checked on hardware.
- **High ISO NR in Log.** Unlocked for Log tone in **H.265 10-bit and ProRes 422** only, using Nikon's stock Zf NR tables. ProRes RAW and N-RAW remain excluded.
- **Diagnostic surfaces.** A few stock diagnostic/satellite icon paths remain unchanged and are not re-badged for S-Log3 or Log3G10.

## Anamorphic desqueeze

- **Panel-only vertical squeeze.** LCD and EVF main video rectangles are scaled vertically (including with Open Gate), but **AF boxes, touch focus and the zoom navigator are not remapped**, so overlays may sit out of alignment with the stretched preview.
- **No HDMI or playback desqueeze.** HDMI output and camera playback stay in stock geometry.
- **Always writes aspect metadata when active.** There is no separate tagging switch. Whenever desqueeze is on, MOV `tkhd` display width, ProRes `pasp` and H.265 coprime VUI SAR are written together. Because H.265 clips carry both `tkhd` and VUI SAR, check whether your player or NLE applies only one of them. N-RAW (`.NEV`) has no dedicated aspect tag writer.

## Stills

- **No Lossless RAW in C15/C30 bursts.** Nikon's HSFC pipeline does not include the Lossless Compressed RAW stage. If Lossless is saved, C15/C30 shoots **High Efficiency★ (HE★)** and shows Lossless greyed out without overwriting your saved Lossless setting; leaving C15/C30 restores Lossless automatically. Explicitly choosing HE does update your saved setting.
- **Continuous H+ frame rate.** The 14–17 fps choices switch effective RAW depth to 12-bit and temporarily suspend photo flicker reduction without modifying your saved settings, restoring 14-bit and stock pacing on exit. Note that custom `14 fps` requests 71 ms in electronic shutter as well, whereas `Standard (14-bit)` keeps stock electronic 66 ms. The 58 ms request at 17 fps is verified only in QEMU; real sensor readout speed has not been measured at 17 fps.
- **Image area crops.** 4:3 is photo-only (movie mode falls back to stock DX). Movie behaviour for the other new photo slots (APS-H, 2.39:1, 65:24) is untested. No captured NEF or JPEG files from the new crop areas have been produced on this build.
- **Pixel Shift merge requires exFAT.** In-camera merging writes long-name `.NEFX` files (`_NZF..._MERGED.NEFX`). FAT32 cards fail fast at the filename probe without modifying source NEFs. End-to-end QEMU merging has been run on a 16-frame set; 4-, 8- and 32-frame merges have math and source checks only.
- **Sub-second intervals.** Verified statically only (0.1–0.9 s in 0.1 s steps); real cadence under buffer load or long exposures is untested.

## Displays, audio, settings and modules

- **Battery percentage & live focal length.** Battery percentage shows bare digits (no `%` sign) and its toggle inside **Battery info** cannot be added individually to My Menu (add **Battery info** instead). Live focal length applies to Photo Live View only and does not synthesize values for unregistered manual lenses.
- **Custom shutter sound.** Must be `SHUTTER.WAV` in the memory card root: canonical 44-byte WAV, 48 kHz, 16-bit PCM, stereo, at most 65,492 bytes of audio data (~0.34 s), with no trailing chunks. Physical speaker output has not been verified.
- **Settings persistence and export.** Custom settings flush on normal power-off (sudden power loss can discard recent changes) and are reset by **Reset all settings**, but are **not** exported or imported by **Save/load menu settings (NCSET)**.
- **Do not load superseded card modules.** The integrated build includes the Fenestra `link81` runtime for separate modules such as `zf-topscreen`, `zf-focus-spoof` and `zf-overheat`, but loading older card modules that duplicate integrated features will conflict with built-in hooks.
