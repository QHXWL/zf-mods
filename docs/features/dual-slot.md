<p align="right"><b>English</b> | <a href="dual-slot.zh-CN.md">简体中文</a></p>

# Secondary slot video (Overflow / Backup / Proxy)

- **Library feature:** `20-dual-slot` — "Secondary slot video"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.06 (B-HWFIX2-r1), candidate SHA-256 `69aa2e71…c16`
- **Status:** Menu + Overflow + Proxy implemented (lane 5).
  Static-verified; QEMU boot/shutter gates pass. **Backup is INERT.**

## Menu

- Secondary slot video page `PT[0x59A]`: Overflow / Backup / Proxy
  (3 rows, items `0x5B22/23/24`, DSID `0x06001E37`).
- Custom icon `0x734E` (72×36 PNG, slot `0x4098AE70`).
- Entry rows: `pid0x100` row `0x5B20`, `pid0x3E4` row `0x5B21`,
  My Menu cat2. Summary binder maps the stored value to the
  stock/`0x734E` icons.

## Recording status — exact

- **Overflow: ACTIVE (Tier A).** exFAT segment-limit init hooks
  (`0x40D0A9A0` / `0x40D0A460`) raise the total ceiling from the
  medium-table free source when the twin card is ready
  (status 5, ≥256 MiB). FAT and non-Overflow paths stay stock.
  Degrades to stock stop-at-full if stock configures 1 segment.
- **Proxy: ACTIVE for RAW dual-stream (Tier B).** Synced dual-slot
  DCF via `0x40874E84` / `0x40875A0C` call shape cloned from the
  stock photo wrapper. Only RAW dual-stream codecs with a proxy
  engine (ProRes RAW / N-RAW incl. Open Gate) reroute the proxy
  to slot 2; every failure path leaves the stock Slot-1 proxy
  untouched. Single-stream codecs record primary-only in all modes.
- **Backup: INERT.** The menu stores the choice; recording remains
  stock single-slot. The MOVFS async tee (Tier C) was skipped
  (final): no defined twin state machine, and guessing risks
  corrupting the primary file.

## Playback (video)

- `PT[0x69E]` "Delete from both slots (video)" and `PT[0x626]`
  "Dual-format recording PB slot (video)" (`pid0x263` relocated,
  13→15 rows @`0x40993800`).
- Playback twin gates 1–4 plus four cross-slot MP4 resolvers.
- **Gate 5 skipped (final):** the photo slot-preference filter has
  no video-pair slot; `PT[0x626]`/DSID `0x06001E21` is stored and
  displayed, the filter itself remains stock photo logic.
