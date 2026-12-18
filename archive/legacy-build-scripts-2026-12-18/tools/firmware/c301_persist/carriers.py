#!/usr/bin/env python3
"""Carrier table for the v2-lineage persistence audit.

Lineage (release-correct):
  stock bfc1ef4e -> v2+lang e4c9f54d -> N-RAW 42cf724b -> Log3G10 328cf259
  -> video r10 55ad3598 (package eee34a1c...).

``status`` values:
  integrated-55ad   writer+reader present in 55ad3598 (verify in image)
  stock-only        stock writer/reader in all v2 images (328c included)
  phase1-only       exists only in the phase-1 lineage (37acd322...);
                    NOT integrated in v2 -- entry gives the correct key
                    for a v2 port (registry-verified dormant in e4c9/55ad)
Expected descriptor fields are those read from e4c9f54d (identical in
328cf259 and 55ad3598; asserted by the tests).
"""
from __future__ import annotations

# name: (dsid, type, size, ptr, aux, rom_word, group_flags28, status, note)
CARRIERS = {
    "shared_quality": dict(
        dsid=0x02000E25, type=0, size=1, ptr=0x0A03E4E134,
        aux=0x43DEA454, rom=0x0, flags=1, status="integrated-55ad",
        note="byte0 = stock bool item 0x25; bytes1..3 = padding before "
             "item 0x26 (u32 @E138). Custom codec: ProRes422 grade bits0-1, "
             "N-RAW tier bits10-11, ProResRAW bit12 (shift-12 synthetic), "
             "marker bits13-15=0xC000 in payload, CRC-8 bits24-31. "
             "Writer qm_store (direct CAS store) + SNOR_SAVE; reader "
             "qm_hydrate via og_persist_boot/reinit hooks in 55ad only."),
    "tone_nraw": dict(
        dsid=0x04000E51, type=9, size=4, ptr=0x0A03E4E214,
        aux=0x43DEA534, rom=0x0, flags=1, status="stock-only",
        note="stock per-format Tone Mode (N-RAW): 0=SDR, 2=N-Log."),
    "tone_proraw": dict(
        dsid=0x04000E52, type=9, size=4, ptr=0x0A03E4E218,
        aux=0x43DEA538, rom=0x0, flags=1, status="stock-only",
        note="stock per-format Tone Mode (ProRes RAW): 0=SDR, 2=N-Log."),
    "tone_pr422_menu": dict(
        dsid=0x06000E41, type=9, size=4, ptr=0x0A03E4E1D4,
        aux=0x43DEA4F4, rom=0x0, flags=1, status="stock-only",
        note="stock menu Tone Mode (ProRes 422): 0=SDR, 2=N-Log."),
    "tone_h265_menu": dict(
        dsid=0x06000E42, type=9, size=4, ptr=0x0A03E4E1D8,
        aux=0x43DEA4F8, rom=0x0, flags=1, status="stock-only",
        note="stock menu Tone Mode (H.265): 0=SDR, 1=HLG, 2=N-Log."),
    "tone_engine": dict(
        dsid=0x03000E2E, type=9, size=4, ptr=0x0A03E4E158,
        aux=0x43DEA478, rom=0xF, flags=1, status="stock-only",
        note="engine/effective tone derived by stock engine; read-only "
             "for custom lanes. rom default 0xF is a stock bitfield, "
             "not a menu enum."),
    "file_type": dict(
        dsid=0x06000E07, type=9, size=4, ptr=0x0A03E4DFE4,
        aux=0x43DEA304, rom=0x2, flags=1, status="stock-only",
        note="stock movie file-type byte (ft 3=H265,4=PR422,5=PRRAW,6=NRAW "
             "in v2 caves). Stock-written; custom caves only read it."),
    "log_family": dict(
        dsid=0x06000E5B, type=9, size=4, ptr=0x0A03E4E23C,
        aux=0x43DEA55C, rom=0x0, flags=1, status="phase1-only",
        note="per-format Log CRC-8 carrier (c301_log, phase-1 lineage "
             "only). Dormant registered u32 in v2 registry (rom=0); "
             "v2 port must add prop_set+SNOR_SAVE writer and "
             "prop_get hydrate (see REPORT fix F2)."),
    "battery_toggle": dict(
        dsid=0x06000E5E, type=9, size=4, ptr=0x0A03E4E248,
        aux=0x43DEA568, rom=0x0, flags=1, status="phase1-only",
        note="battery HUD toggle (c301_battery, phase-1 only) -- NOT "
             "dormant in stock: bank-7 code prop_gets/prop_sets the "
             "same slot (e.g. 0x4058605C, 0x40586A34). v2 port must "
             "move to 0x06000E62 @0x0A03E4E258 (group0E item0x62, "
             "type9/rom0, zero bank constructions in e4c9) and add "
             "prop_set + SNOR_SAVE flush (REPORT F3)."),
    "hh_depth": dict(
        dsid=0x0600040B, type=9, size=4, ptr=0x0A03E4AB30,
        aux=0x43DE7190, rom=0x158, flags=1, status="phase1-only",
        note="H/H+ RAW depth carrier 1/2/3 (phase-1). NOT dormant: "
             "stock bank-3 code prop_gets 0x0300040B (same slot) at "
             "0x404E9638/0x405EB570, rom=0x158. v2 port must move to "
             "0x06000412 @0x0A03E4AB4C (group4 item0x12, type9/rom0, "
             "zero bank constructions in e4c9) or QEMU-prove the "
             "bank-3 consumers tolerate 1/2/3 (REPORT F4)."),
    "raw_ad_bits": dict(
        dsid=0x0600040A, type=9, size=4, ptr=0x0A03E4AB2C,
        aux=0x43DE718C, rom=0x1, flags=1, status="stock-only",
        note="stock sibling of hh_depth (RawAdBits); hh_depth effective "
             "policy must not overwrite it."),
    "raw_compression": dict(
        dsid=0x06000409, type=9, size=4, ptr=0x0A03E4AB28,
        aux=0x43DE7188, rom=0x3, flags=1, status="stock-only",
        note="stock RAW compression u32 @AB28 (group4 item9). "
             "hh_depth parent page reads it; must stay stock-written."),
    "d3_prerelease": dict(
        dsid=0x02001945, type=9, size=4, ptr=0x0A03E4F18C,
        aux=0x43DEB0DC, rom=0x0, flags=1, status="phase1-only",
        note="stock d3 pre-release DS (group0x19 item0x45). Stock range "
             "descriptor @aux = {0,3,1,1} (codes 0..3) in all v2 images; "
             "phase-1 extension to codes 0..10 (range {0,10,1,1} + "
             "item_map/bound patches) is NOT in v2 (REPORT F5)."),
    "release_submode": dict(
        dsid=0x06000205, type=9, size=4, ptr=0x0A03E4A884,
        aux=0x43DE7044, rom=0x0, flags=1, status="phase1-only",
        note="stock continuous-release submode DS (group2 item5). "
             "Menu summary reads it @0x405FD6AC (bound cmp #7 @0x405FD6B0, "
             "item_map @0x42A28A70). Stock values 0..6; C20=7/C25=8 "
             "stored here persist (group2 flags=1). The volatile "
             "derived engine submode is a DIFFERENT slot: low16 "
             "0x1F26 @0x0A03E5C250 (group0x1F flags=0, reset at boot) -- "
             "phase-1 adapter remaps 7->6, 8->3 only there. Never store "
             "C20/C25 in 1F26 (REPORT F6)."),
    "still_area_crop": dict(
        dsid=0x07000500, type=9, size=4, ptr=0x0A03E4AF88,
        aux=0x43DE75E8, rom=0x0, flags=1, status="phase1-only",
        note="stock still-area/crop DS (group5 item0) written by stock "
             "page-43 OK handlers via prop_set; phase-1 stills lane "
             "reuses it for new crop rows. Stock carrier, already "
             "correct region; v2 port must keep stock writer and only "
             "extend row/item maps (REPORT F7)."),
    "mymenu_select": dict(
        dsid=0x0000471C, type=9, size=4, ptr=0x0A03E58DA8,
        aux=0x43DF4C88, rom=0x0, flags=1, status="stock-only",
        note="My Menu tab select (group0x47 item0x1C, cls22)."),
    "mymenu_list": dict(
        dsid=0x0000471D, type=10, size=40, ptr=0x0A03E58DAC,
        aux=0x43DF4C8C, rom=0x0, flags=1, status="stock-only",
        note="My Menu 20x u16 list, type-10 array set via 0x40FDBD64 "
             "(memcpy min(size,w1)). Group 0x47 flags=1 (main record)."),
    "recent_list": dict(
        dsid=0x0000471E, type=10, size=40, ptr=0x0A03E58DD4,
        aux=0x43DF4CB4, rom=0x0, flags=1, status="stock-only",
        note="Recently-set-items 20x u16 list (prop_set journal feeds "
             "it; journal append 0x410B43BC)."),
}

# Menu-page / item identifiers (not DS keys) that persistence depends on.
MENU_ITEMS = {
    "battery_setup_item": 0x5B00,
    "battery_catalog_item": 0x5B01,
    "hh_depth_parent_item": 0x46A0,
    "hh_depth_page_field": 0x1E2,   # parent tab stores page-1 (0x1E3-1)
    "hh_depth_page": 0x1E3,
    "c20_item": 0x469E,
    "c25_item": 0x469F,
    "d3_item_0p1": 0x4697,          # ..0x469D for 0.1..0.9 custom rows
}
