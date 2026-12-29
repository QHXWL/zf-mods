#!/usr/bin/env python3
"""Sync zf-mods + all 16 EXPEED 7 AF model variants into zf-fw-repacker's deterministic ZFMLIB02 container.

Architecture (Cohesive Grouped-Bank Partition of all 40 features = 256 zero-conflict combinations + 7-slot AF variants):
  - Mandatory default base (`base-essentials`, required=True, ALWAYS ON — the Minimum Mod):
      10 features: 00-platform (Fenestra), 01-language, 22-battery, 29-focal-length, 19-pixel-shift,
                   26-shutter-sound, 28-localization, 30-menus, 31-settings, 32-runtime
  - 8 cohesive, zero-conflict selectable banks (toggle ANY 0..=8 on top of base-essentials -> 256 combinations, 64 glue masks 00..63):
      1. photo-shooting     (glue_bit=0, 5 features: 16-image-area, 17-burst, 18-hplus-fps, 27-sub1s-interval, 48-date-stamp)
      2. video-log          (glue_bit=1, 10 features: 10-video-core, 11-nraw, 12-open-gate, 13-prores, 14-video-quality, 15-log, 23-log-nr, 21-desqueeze, 34-5k4, 46-vertical-video)
      3. focus-lens         (glue_bit=2, 5 features: 38-noncpu-mf-assist, 40-focus-box-color, 47-spaf-subject-detection, 50-face-priority, 51-ai-af)
      4. controls-picctrl   (glue_bit=3, 6 features: 35-picctrl, 36-delete-button, 37-auto-unlock, 39-hide-creative20, 45-clean-nef-grain, 49-imenu-page2)
      5. shutter-shield     (glue_bit=4, 1 feature: 42-shutter-shield)
      6. focus-spoof        (glue_bit=5, 1 feature: 41-focus-spoof)
      7. qwerty-keyboard    (pure additive, 1 feature: 43-qwerty-keyboard)
      8. af-models          (pure additive, 1 feature: 33-afmodels; backed by 7 NOR slots x 16 binary XOR variants!)

Never opens, hashes, or logs any private key, body stream, or K8 digest suffix file.
"""
from __future__ import annotations

import argparse
import ast
import binascii
import concurrent.futures
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

# Binary container header magic and cross-platform default paths for the embedded library builder.
MAGIC = b"ZFMLIB02"
ZLIB_LEVEL = 6
_REPO_ROOT = Path(__file__).resolve().parents[1]
if (_REPO_ROOT.parent / "scripts" / "library").is_dir():
    _DEFAULT_MODS_CANDIDATE = _REPO_ROOT.parent
    _WORKSPACE_ROOT = _DEFAULT_MODS_CANDIDATE.parent
else:
    _WORKSPACE_ROOT = _REPO_ROOT.parent
    _DEFAULT_MODS_CANDIDATE = _WORKSPACE_ROOT / "zf-mods"


def _detect_default_python() -> Path:
    env_py = os.environ.get("ZF_BUILD_PYTHON")
    if env_py:
        return Path(env_py).expanduser()
    for candidate in (
        _WORKSPACE_ROOT / ".venvs" / "zf-build" / "Scripts" / "python.exe",
        _WORKSPACE_ROOT / ".venvs" / "zf-build" / "bin" / "python",
        _WORKSPACE_ROOT / ".venvs" / "zf-build" / "bin" / "python3",
    ):
        if candidate.is_file():
            return candidate
    return Path(sys.executable)


DEFAULT_ZF_MODS = Path(os.environ.get("ZF_MODS_DIR", str(_DEFAULT_MODS_CANDIDATE))).expanduser()
DEFAULT_PYTHON = _detect_default_python()
DEFAULT_OUT_DIR = _REPO_ROOT / "embedded"

# Nikon Zf C3.01 EG address-space constants:
#   - W2_SITE_VA: 8-byte MOVZ/MOVK W2 boot-copy upper-bound instruction pair patched dynamically.
#   - CODE_BASE / DATA_DELTA: virtual-address-to-EG-file-offset mapping for code (<0xA0000000) vs data.
#   - EG_START: byte offset of the EG image inside an encrypted/stock Z_f_0301.bin package.
W2_SITE_VA = 0x41147D80
W2_STOCK_END = 0x408D3EF0
W2_LIMIT = 0x40A00000
CODE_BASE = 0x40160000
DATA_THRESHOLD = 0xA0000000
DATA_DELTA = 0x9FE091000
EG_START = 0x260 + 0x8E0D4  # BODY_OFFSET (0x260) + EG_BODY_OFFSET (0x8E0D4) = 0x8E334

BASE_BANK_ID = "base-essentials"
AF_BANK_ID = "af-models"

# Proven Minimum Base (10 features incl. Fenestra) + 8 Cohesive Zero-Conflict Selectable Banks (exact 40/40 partition of all features).
BANK_DEFS: list[dict[str, object]] = [
    {
        "id": "base-essentials",
        "name": "Minimum Mod Essentials",
        "tagline": "Always-on base: Fenestra (.wlm loader), 29 languages, Battery %, Focal Length, Pixel Shift, Shutter Sound & core menus",
        "description": (
            "Mandatory default base included in every build (the Minimum Mod): Fenestra link81 runtime "
            "and SD .wlm module loader, all 29 Nikon menu languages, live numeric battery percentage "
            "and focal length HUD readouts with Setup toggles, in-camera Pixel Shift multi-shot merge, "
            "custom electronic shutter sounds, localized menus, persistent settings, and EXPEED 7 runtime fixes."
        ),
        "required": True,
        "glue_bit": None,
        "features": [
            "00-platform",
            "01-language",
            "22-battery",
            "29-focal-length",
            "19-pixel-shift",
            "26-shutter-sound",
            "28-localization",
            "30-menus",
            "31-settings",
            "32-runtime",
        ],
    },
    {
        "id": "photo-shooting",
        "name": "Photo Shooting, Crops, Burst, Interval & Date Stamp",
        "tagline": "Custom crops (HX, 4:3, 2.39:1, 65:24), Auto DX, Retain Full RAW, C15/C30 RAW Pre-Capture, RSF, H+ 14–17 fps, 0.1–0.9 s Interval & JPEG Date Stamp",
        "description": (
            "Complete stills, burst, interval & date-stamp upgrade bank (zero video dependency): 4 new photo image areas "
            "with exact lens correction and Retain Full RAW in crop, Auto DX crop toggle, C15/C30 RAW and "
            "RAW+JPEG bursts with pre-release capture, Recall Shooting Functions, Continuous H+ 14–17 fps, "
            "sub-second (0.1–0.9 s) interval timer shooting, and film-style 7-segment LED date stamp on JPEGs only."
        ),
        "required": False,
        "glue_bit": 0,
        "features": [
            "16-image-area",
            "17-burst",
            "18-hplus-fps",
            "27-sub1s-interval",
            "48-date-stamp",
        ],
    },
    {
        "id": "video-log",
        "name": "Pro Video, Full Log Colors & Vertical Video",
        "tagline": "6K N-RAW, ProRes 422 & RAW, 3:2 Open Gate, 5.4K / 4.8K OG, H.265 Bitrate, S-Log3 & ZR Log3G10, Log NR, Anamorphic & 6-mode Vertical Video rotation",
        "description": (
            "Full EXPEED 7 cinema, hardened Log color & vertical-video suite (zero photo dependency): 6K/4K 12-bit N-RAW, "
            "ProRes 422 10-bit & ProRes RAW 12-bit, 3:2 Open Gate, 5.4K (5376x3024) & 4800x3200 Open Gate, "
            "H.265 100%–20% bitrate tiers, Sony S-Log3 (analytical Zf S-Gamut3.Cine) & RED Log3G10 "
            "(Nikon ZR tone-3 REDWideGamutRGB calibration adapted to Zf, unclamped 229-knot curve, ZR 2/2/1 H.265 VUI/colr, "
            "CPXS cache fixes, shared View Assist concurrency & High ISO Log NR), 1.25x–2.00x Anamorphic desqueeze, "
            "and 6-mode Vertical Video / manual MP4 rotation metadata."
        ),
        "required": False,
        "glue_bit": 1,
        "features": [
            "10-video-core",
            "11-nraw",
            "12-open-gate",
            "13-prores",
            "14-video-quality",
            "15-log",
            "23-log-nr",
            "21-desqueeze",
            "34-5k4",
            "46-vertical-video",
        ],
    },
    {
        "id": "focus-lens",
        "name": "Focus Assist, Box Color & Custom AF",
        "tagline": "Non-CPU MF Assist, a10 Focus point display (box color), and CSM a Focus (a3/a8): Single-point AF subject detection, Face Priority & AI AF",
        "description": (
            "Grouped manual-focus, focus-display & AF-behavior suite: Non-CPU manual lens PDAF rangefinder and green focus confirmation, "
            "Custom Settings a10 Focus point display (Red or OLED White with black inner/outer borders), and CSM a Focus entries under "
            "a3/a8 for Single-point AF subject detection, Face priority with registered VIP face AF, and AI AF tracking policy and threshold tuning."
        ),
        "required": False,
        "glue_bit": 2,
        "features": [
            "38-noncpu-mf-assist",
            "40-focus-box-color",
            "47-spaf-subject-detection",
            "50-face-priority",
            "51-ai-af",
        ],
    },
    {
        "id": "controls-picctrl",
        "name": "Picture Control, Controls, Film Grain & i-Menu",
        "tagline": "Cloud PicCtrl 1–9, Hide Creative 1–20, Delete Button (f2/g2), AUTO Unlock, Clean NEF Film Grain & 2-Page Photo/Video i-Menu",
        "description": (
            "Grouped Picture Control, custom-button, metadata & i-Menu suite: Manage Picture Control Cloud slots 1–9, "
            "runtime Hide Creative 1–20 toggle, independent Delete button customization in f2 (photo) and "
            "g2 (movie), AUTO mode unlock for Picture Controls (Photo/Video/HLG) and Shutter Type (d6), "
            "Clean NEF Film Grain toggle (save grain in RAW metadata off/on), and 2-page 24-slot Photo and Video i-Menu with Store-B persistence."
        ),
        "required": False,
        "glue_bit": 3,
        "features": [
            "35-picctrl",
            "36-delete-button",
            "37-auto-unlock",
            "39-hide-creative20",
            "45-clean-nef-grain",
            "49-imenu-page2",
        ],
    },
    {
        "id": "shutter-shield",
        "name": "Shutter Shield (Power-Off & Lens Change)",
        "tagline": "Setup menu toggles above Battery info: late Phase-3 Power-Off & electronic lens-change Rear curtain shield with motion interlock",
        "description": (
            "Independent hardware-safety bank (Rev-6.1, 17 hooks) adding two default-OFF Setup (Wrench) menu toggles "
            "directly above Battery info: Power-off shutter shield (zero-cost stock bypass when OFF; when ON, "
            "closes Rear curtain at late Phase-3 PoNR using a positive power-off allowlist that rejects Standby Timer "
            "App=3/SysC=2 and Switch-OFF battery/card boots, non-blocking rapid OFF->ON cancel, skips Dead Battery/"
            "Overtemp, restores native 0x40F26C8C TG completion, serializes against 12 HW motion flags, and always "
            "auto-reopens cleanly on Power-ON including bare mount) and Close shutter on lens change (hot electronic "
            "Z-mount & FTZ/ETZ detach close & attach reopen with monotonic-clock debounce, cooldown, oscillation "
            "breaker, decoupled 1-shot state invariants, and isolated H11 physical body S2 0x40 / deferred 0x10 "
            "recovery while leaving non-CPU manual lenses and stock 0x0A0282D800 untouched)."
        ),
        "required": False,
        "glue_bit": 4,
        "features": ["42-shutter-shield"],
    },
    {
        "id": "focus-spoof",
        "name": "Photo LV 60 Hz & Z8 Lens Body ID",
        "tagline": "Setup menu toggles above Battery info: unconditional 60 Hz Photo Live View (idle/Rear LCD) & 13-hook session-latched Z8 Z-mount Body ID",
        "description": (
            "Independent selectable focus/lens boost bank adding two default-OFF toggles in the Setup menu, "
            "above Battery info: Photo live view 60 Hz (keeps Rear LCD and Stage-1 idle Photo LV at 59.94 Hz with an "
            "unconditional Movie-mode guard while keeping Stage-2 Deep Eco 7.493 Hz, Starlight min-FPS floor, and HSFC "
            "pre-capture stock) and Z8 lens body ID (replaces Zf 0x6F with Z8 0x6C across all 7 SPI1 TX/RX sites with an "
            "acquire/release atomic 4-hook mount-session lifecycle latch, leaving USB/PTP/EXIF and hotshoe Speedlight untouched)."
        ),
        "required": False,
        "glue_bit": 5,
        "features": ["41-focus-spoof"],
    },
    {
        "id": "qwerty-keyboard",
        "name": "QWERTY On-Screen Keyboard",
        "tagline": "Standard QWERTY layout for uppercase & lowercase keyboards (Image Comment, Copyright, Picture Control, Wi-Fi/FTP & IPTC)",
        "description": (
            "Pure-additive keyboard upgrade converting Nikon's ABCD uppercase and lowercase on-screen keyboards to "
            "standard 4x10 QWERTY (Row 0: 1–9, 0, Row 1: QWERTYUIOP, Row 2: ASDFGHJKL_, Row 3: ZXCVBNM + Space + Aa&) "
            "across text-entry modes 1–4 while keeping file names (Nikon's order), IPv6 hex, IPv4 digits, and symbols untouched."
        ),
        "required": False,
        "glue_bit": None,
        "features": ["43-qwerty-keyboard"],
    },
    {
        "id": "af-models",
        "name": "Optimized AF Subject Detection Models",
        "tagline": "Upgraded EXPEED 7 subject-detection neural network weights (7 NOR slots, 16 selectable variants: Hayes E7.5-preview + YCX81)",
        "description": (
            "Replaces stock subject-detection weights with optimized EXPEED 7 AF models (~8.5 MB across "
            "7 NOR slots) with per-slot variant selection including Hayes E7.5-preview (Bird default) and YCX81 models "
            "for Bird, People, Animal, Vehicle, Airplane, Auto Animal, and Auto Vehicle."
        ),
        "required": False,
        "glue_bit": None,
        "features": ["33-afmodels"],
    },
]

# 7 EXPEED 7 AF NOR Slots & all 16 upstream optimized variants (+ stock option per slot).
# Weight-only byte ranges inside the NeuPro-S QDATA blobs for Auto Animal and Auto Vehicle.
# Bytes outside these ranges are runtime headers/metadata and must remain byte-identical to stock.
QDATA_ANI_RANGES = (
    (0x3680, 0x672), (0x3D50, 0x2056), (0x5E20, 0x127E), (0x70F0, 0x40FE), (0xB290, 0x48FA),
    (0xFC30, 0x48FE), (0x145D0, 0x91F2), (0x1D910, 0x121FA), (0x418A0, 0x121FE), (0x53BE0, 0x243FE),
    (0x78260, 0x483FA), (0xC08E0, 0x1BFF), (0xC28E0, 0x6F), (0xC29AC, 0x3), (0xC4F20, 0x121FA),
    (0xD7260, 0x121FE), (0xE95A0, 0x1B2FE), (0x104A80, 0x1500), (0x106280, 0xCF),
)
QDATA_VEH_RANGES = (
    (0x33C0, 0x676), (0x3A90, 0x2052), (0x5B60, 0x127E), (0x6E30, 0x40FE), (0xAFD0, 0x48FE),
    (0xF970, 0x48FE), (0x14310, 0x91FE), (0x1D650, 0x121FA), (0x415E0, 0x121F6), (0x53920, 0x243FE),
    (0x77FA0, 0x483FA), (0xC0620, 0x1CD3), (0xC47F0, 0x121FE), (0xD6B30, 0x243F5), (0xFB1B0, 0x1CCF),
)

AF_SLOTS: list[dict[str, object]] = [
    {
        "id": "people",
        "name": "People (PCNNP 700)",
        "engine": "IPU / PCNNP",
        "input_size": "320×240",
        "kind": "pcnn",
        "nor_va": 0x42070000,
        "payload_va": 0x420700F0,
        "hoff": 0xF0,
        "plen": 0x13D9EC,
        "z8m1_slot": 5,
        "default_variant": "opt",
        "variants": [
            {
                "id": "opt",
                "label": "Optimized (Default)",
                "filename": "ipu/PCNNP700.BIN",
                "z8m1_model": 0x2BC,
                "role": "Recommended Default",
                "best_for": "Portraits, low light, backlit and small/distant faces & eyes",
                "strengths": "Improved eye/face lock in dim light, occluded/profile poses, and smaller subjects",
                "tradeoffs": "None observed vs stock",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": True,
                "is_stock": False,
            },
        ],
    },
    {
        "id": "animal",
        "name": "Animal (PCNNP 740)",
        "engine": "IPU / PCNNP",
        "input_size": "320×240",
        "kind": "pcnn",
        "nor_va": 0x42260000,
        "payload_va": 0x422600B0,
        "hoff": 0xB0,
        "plen": 0x11C944,
        "z8m1_slot": 6,
        "default_variant": "opt",
        "variants": [
            {
                "id": "opt",
                "label": "Optimized (Default)",
                "filename": "ipu/PCNNP740.BIN",
                "z8m1_model": 0x2E4,
                "role": "Recommended Default",
                "best_for": "Pets, wildlife, dark fur, low light, and side/profile animal eyes",
                "strengths": "Higher recall on dark coats, low-light animal eyes/heads, and distant subjects",
                "tradeoffs": "None observed vs stock",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": True,
                "is_stock": False,
            },
        ],
    },
    {
        "id": "bird",
        "name": "Bird (PCNNP 744)",
        "engine": "IPU / PCNNP",
        "input_size": "320×240",
        "kind": "pcnn",
        "nor_va": 0x42380000,
        "payload_va": 0x423800B0,
        "hoff": 0xB0,
        "plen": 0x178E2E,
        "z8m1_slot": 0,
        "default_variant": "e75_preview",
        "variants": [
            {
                "id": "e75_preview",
                "label": "E7.5-preview — Hayes Retrained Bird AF (Default)",
                "filename": "e7.5-preview/PCNNP744_E75_PREVIEW.BIN",
                "z8m1_model": 0x8,
                "role": "Recommended Default (E7.5-preview)",
                "best_for": "General birding, forest & occluded birds, small/distant birds, dark eyes, and cleaner empty scenes",
                "strengths": "Overall 72.3 vs 59.4 stock; Eye 80.6% (dark-eye 68.6%), small birds 90.1%, forest AP 67.4, 0.0% false eyes, 8.9% empty triggers",
                "tradeoffs": "Preview release by Hayes (CC BY-NC-SA 4.0); input stem unchanged from stock E7",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "Hayes (CC BY-NC-SA 4.0)",
                "source_repo": "https://github.com/NNIIYYYX/e7.5-preview",
                "is_default": True,
                "is_stock": False,
            },
            {
                "id": "v4",
                "label": "V4 — YCX81 Pose-Balanced All-Rounder",
                "filename": "ipu/PCNNP744_V4.BIN",
                "z8m1_model": 0x4,
                "role": "YCX81 All-Rounder Alternative",
                "best_for": "General birding, mixed woodland & flight, frontal/tucked/dark birds",
                "strengths": "#1 Eye30 0.5934, #1 Frontal/Tucked/Dark Bird, 96.9% Idle / 90.0% AF-ON clean",
                "tradeoffs": "Slightly lower single-frame Eye30 peak than V3_CAL",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
            {
                "id": "v3_cal",
                "label": "V3 Calibrated — Eye-Focused Alternative",
                "filename": "ipu/PCNNP744_V3_CAL.BIN",
                "z8m1_model": 0x3,
                "role": "Eye-Priority Alternative",
                "best_for": "Perched birds, low-light/motion-blur eye lock, frontal bird eyes",
                "strengths": "Highest single-frame Eye30: 88.3% CUB / 69.6% low-light / 64.7% blur / 47.2% frontal (+0.75 eye bias)",
                "tradeoffs": "Slightly higher false-positive rate in twigs than V3",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
            {
                "id": "v3",
                "label": "V3 — Ultra-Low False Positives",
                "filename": "ipu/PCNNP744_V3.BIN",
                "z8m1_model": 0x3,
                "role": "Cleanest Background Rejection",
                "best_for": "Dense woods, tangled branches, twigs, reeds, and cluttered backgrounds",
                "strengths": "98.3% Idle / 96.2% AF-ON start / 93.5% no-box (14.5× lower FP than V2)",
                "tradeoffs": "Lower aggressive eye pickup than V4 / V3_CAL on small/obscured eyes",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
            {
                "id": "v2",
                "label": "V2 — Open-Sky Long-Range BIF",
                "filename": "ipu/PCNNP744_V2.BIN",
                "z8m1_model": 0x2,
                "role": "Long-Range Open-Sky BIF",
                "best_for": "Distant birds in flight (<64 px) against clean open sky or water",
                "strengths": "Highest <64px AF-Start 63.0% and low-light body 97.0%",
                "tradeoffs": "Higher twig false-positive rate (74.5% clean in cluttered woods)",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
        ],
    },
    {
        "id": "vehicle",
        "name": "Vehicle (PCNNP 750)",
        "engine": "IPU / PCNNP",
        "input_size": "320×240",
        "kind": "pcnn",
        "nor_va": 0x42500000,
        "payload_va": 0x425000B0,
        "hoff": 0xB0,
        "plen": 0x113E7E,
        "z8m1_slot": 7,
        "default_variant": "opt",
        "variants": [
            {
                "id": "opt",
                "label": "Optimized (Default)",
                "filename": "ipu/PCNNP750.BIN",
                "z8m1_model": 0x2EE,
                "role": "Recommended Default",
                "best_for": "Motorsports, small/distant cars & bikes, night/low-light, helmets",
                "strengths": "+12.1 pp Low-Light FrontCab, 2.9× Small vehicle recall, strong helmet recovery",
                "tradeoffs": "Slightly lower pickup on very large frame-filling vehicles vs CAL",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": True,
                "is_stock": False,
            },
            {
                "id": "cal",
                "label": "Calibrated — Large Frame-Filling Vehicles",
                "filename": "ipu/PCNNP750_CAL.BIN",
                "z8m1_model": 0x2EE,
                "role": "Close-Range / Video Alternative",
                "best_for": "Larger frame-filling vehicles in Vehicle mode & Auto video",
                "strengths": "47.6% vs 42.2% good light, 23.7% vs 16.9% at -3EV on large vehicles",
                "tradeoffs": "~2 pp lower recall on small/distant vehicles vs Default",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
        ],
    },
    {
        "id": "airplane",
        "name": "Airplane / Mode 6 (PCNNP 754)",
        "engine": "IPU / PCNNP",
        "input_size": "320×240",
        "kind": "pcnn",
        "nor_va": 0x42620000,
        "payload_va": 0x426200B0,
        "hoff": 0xB0,
        "plen": 0x1781C6,
        "z8m1_slot": 4,
        "default_variant": "opt",
        "variants": [
            {
                "id": "opt",
                "label": "Optimized (Default)",
                "filename": "ipu/PCNNP754.BIN",
                "z8m1_model": 0x2F2,
                "role": "Recommended Default",
                "best_for": "Airshows, distant jets (<64 px), low-light aviation, cockpit tracking",
                "strengths": "+21.8 pp Low-Light, 27× Small <64px recall, Cockpit AP 0.513→0.649",
                "tradeoffs": "None observed vs stock",
                "latency_delta": "0 ms (identical network graph)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": True,
                "is_stock": False,
            },
        ],
    },
    {
        "id": "auto_animal",
        "name": "Auto Mode: Animal (NeuPro-S QDATA)",
        "engine": "NeuPro-S / XM6",
        "input_size": "Auto-Subject",
        "kind": "qdata",
        "nor_va": 0x41E4A730,
        "payload_va": 0x41E4A730,
        "size": 0x108770,
        "head_crc": 0xD77E1A8E,
        "ranges": QDATA_ANI_RANGES,
        "default_variant": "v2",
        "variants": [
            {
                "id": "v2",
                "label": "V2 — Balanced & Anti-Hijack (Default)",
                "filename": "neupro_s/QDATA_ANI_V2.BIN",
                "role": "Recommended Default",
                "best_for": "Auto subject detection across mixed animals, birds, and sky/planes",
                "strengths": "55.0% Clean F1, 97.3% Clean, 7.75× lower small-jet-as-bird hijack, 82.2% CUB bird-eye, 0 wraps",
                "tradeoffs": "Slightly lower extreme-small recall than V1",
                "latency_delta": "0 ms (weight-only QDATA ranges)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": True,
                "is_stock": False,
            },
            {
                "id": "v1",
                "label": "V1 — Maximum Small-Target Recall",
                "filename": "neupro_s/QDATA_ANI.BIN",
                "role": "High-Recall Alternative",
                "best_for": "Very small or low-light animals/birds in Auto subject mode",
                "strengths": "44.4% Small F1 (3.46× stock), 27.9× Low-Light recall, 0 wraps",
                "tradeoffs": "Higher small-jet-as-bird hijack rate than V2",
                "latency_delta": "0 ms (weight-only QDATA ranges)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
            {
                "id": "cal",
                "label": "Calibrated V1 — Quicker Auto Pickup",
                "filename": "neupro_s/QDATA_ANI_CAL.BIN",
                "role": "Aggressive Auto Pickup",
                "best_for": "Faster initial Auto-mode animal acquisition",
                "strengths": "Calibrated V1 with +0.75/+0.75/-0.25/0 objectness bias for quicker pickup",
                "tradeoffs": "More sensitive to background clutter than V2",
                "latency_delta": "0 ms (weight-only QDATA ranges)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
        ],
    },
    {
        "id": "auto_vehicle",
        "name": "Auto Mode: Vehicle + Plane (NeuPro-S QDATA)",
        "engine": "NeuPro-S / XM6",
        "input_size": "Auto-Subject",
        "kind": "qdata",
        "nor_va": 0x41D4BD80,
        "payload_va": 0x41D4BD80,
        "size": 0xFE9B0,
        "head_crc": 0xD77E1A8E,
        "ranges": QDATA_VEH_RANGES,
        "default_variant": "v2",
        "variants": [
            {
                "id": "v2",
                "label": "V2 — Vehicle + Aircraft Upgrade (Default)",
                "filename": "neupro_s/QDATA_VEH_V2.BIN",
                "role": "Recommended Default",
                "best_for": "Auto mode vehicles AND airplanes (pairs with Auto Animal V2)",
                "strengths": "Beats V1 on all 5 vehicle splits + 94.7% FGVC Aircraft F1, 72.2% small-sky F1, 71.8% Auto plane lock w/ ANI_V2, 0 wraps",
                "tradeoffs": "None observed vs V1",
                "latency_delta": "0 ms (weight-only QDATA ranges)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": True,
                "is_stock": False,
            },
            {
                "id": "v1",
                "label": "V1 — Original Optimized",
                "filename": "neupro_s/QDATA_VEH.BIN",
                "role": "Legacy Optimized",
                "best_for": "Original V1 Auto-mode vehicle detection behavior",
                "strengths": "1.82× Clean F1, 16.1× Small F1, 40.1× Low-Light, 0 wraps",
                "tradeoffs": "Lower aircraft F1 and vehicle scores than V2",
                "latency_delta": "0 ms (weight-only QDATA ranges)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
            {
                "id": "cal",
                "label": "Calibrated V1 — Empty-Scene Clean",
                "filename": "neupro_s/QDATA_VEH_CAL.BIN",
                "role": "Ultra-Clean Empty Scenes",
                "best_for": "Eliminating empty-scene vehicle false boxes in Auto mode",
                "strengths": "Calibrated V1 with -0.75/-1.0/-1.0/-0.5 bias for 98.8% empty-frame clean",
                "tradeoffs": "Lower aircraft & dim-vehicle sensitivity than V2",
                "latency_delta": "0 ms (weight-only QDATA ranges)",
                "source_author": "YCX81",
                "source_repo": "https://github.com/YCX81/expeed7-models",
                "is_default": False,
                "is_stock": False,
            },
        ],
    },
]


def sha256_hex(data: bytes) -> str:
    """Return lowercase hex SHA-256 digest of `data`."""
    return hashlib.sha256(data).hexdigest()


def crc32_u32(data: bytes) -> int:
    """Return unsigned 32-bit IEEE CRC-32 of `data`."""
    return zlib.crc32(data) & 0xFFFFFFFF


def va_to_eg_offset(va: int) -> int:
    """Translate a Nikon Zf C3.01 code or data virtual address into its byte offset within the EG image."""
    return va - CODE_BASE if va < DATA_THRESHOLD else va - DATA_DELTA


def encode_w2_endpoint(end: int) -> bytes:
    """Encode the 8-byte AArch64 `movz w8, #lo16; movk w8, #hi16, lsl #16` W2 boot-copy limit at 0x41147D80."""
    if end < W2_STOCK_END or end > W2_LIMIT or (end & 3) != 0:
        raise ValueError(f"invalid W2 endpoint 0x{end:X}")
    return struct.pack(
        "<II",
        0xD2800008 | ((end & 0xFFFF) << 5),
        0xF2A00008 | ((end >> 16) << 5),
    )


def parse_python_assignments(path: Path, wanted: set[str]) -> dict[str, object]:
    """Safely extract literal top-level assignments from a Python file using AST only."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in wanted:
                    found[target.id] = ast.literal_eval(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in wanted and node.value is not None:
                found[node.target.id] = ast.literal_eval(node.value)
    return found


def row_to_xor_record(row: dict[str, object]) -> tuple[str, int, str, str]:
    """Convert a zfbuild trace write row into a stock-independent `(va_hex, size, preimage_sha16, xor_mask_hex)` tuple."""
    va = int(str(row["va"]), 16)
    size = int(row["size"])
    expect = bytes.fromhex(str(row["expect"]))
    post = bytes.fromhex(str(row["post"]))
    if len(expect) != size or len(post) != size:
        raise ValueError(f"row length mismatch at 0x{va:X}")
    old_sha16 = sha256_hex(expect)[:16]
    mask = bytes(a ^ b for a, b in zip(expect, post))
    return (hex(va), size, old_sha16, mask.hex())


def compute_w2_max(caves: list[tuple[int, int, str, str]], rows: list[dict[str, object]]) -> int:
    """Compute the highest VA touched inside the W2 boot-copy region (`W2_STOCK_END..W2_LIMIT`)."""
    end = W2_STOCK_END
    for lo, hi, *_ in caves:
        if lo < W2_LIMIT and hi > W2_STOCK_END:
            end = max(end, hi)
    for row in rows:
        lo = int(str(row["va"]), 16)
        hi = lo + int(row["size"])
        if lo < W2_LIMIT and hi > W2_STOCK_END:
            end = max(end, hi)
    return end


def effective_w2_end(raw_max: int) -> int:
    """Round a raw W2 upper bound up to 4-byte alignment (or keep `W2_STOCK_END` if untouched)."""
    if raw_max > W2_STOCK_END:
        return (raw_max + 3) & ~3
    return W2_STOCK_END


def _compose_mask_worker(task: tuple[int, str, list[str], bool]) -> tuple[int, list[tuple[str, int, str, str]], int, str]:
    """ProcessPool worker entry point: compose one glue-mask feature subset (and optional check_flow)."""
    m, firmware_dir_s, selected, do_flow = task
    firmware_dir = Path(firmware_dir_s)
    if str(firmware_dir) not in sys.path:
        sys.path.insert(0, str(firmware_dir))
    from zfbuild import config as zf_config
    os.environ.update(zf_config.env())
    from zfbuild import context as zf_context
    stock_eg = zf_config.STOCK_EG.read_bytes()
    from zfbuild import donor as zf_donor
    link81_data = zf_donor.link81()
    recs, raw_w2, eg_sha = run_compose(
        zf_context,
        zf_config,
        firmware_dir,
        stock_eg,
        selected,
        "03.01.00",
        verify_flow=do_flow,
        link81_data=link81_data,
    )
    return m, recs, raw_w2, eg_sha


def run_compose(
    zf_context,
    zf_config,
    firmware_dir: Path,
    stock_eg: bytes,
    selected_features: list[str],
    version: str = "03.01.00",
    verify_flow: bool = False,
    link81_data: bytes | None = None,
) -> tuple[list[tuple[str, int, str, str]], int, str]:
    """Run live zfbuild.context.compose (and optional check_flow) in an ephemeral temp dir."""
    with tempfile.TemporaryDirectory(prefix="zf-sync-compose-") as td:
        out_dir = Path(td)
        ctx = zf_context.Context(zf_config.FW, zf_config.MODS, out_dir, stock_eg=stock_eg)
        if link81_data is not None and "00-platform" in selected_features:
            ctx.link81_build = link81_data
        zf_context.compose(ctx, selected_features, version)
        trace = json.loads((out_dir / "trace.json").read_text(encoding="utf-8"))

        if verify_flow:
            r = subprocess.run(
                [str(zf_config.PYTHON), "-B", "-m", "validation.check_flow", str(out_dir)],
                cwd=firmware_dir,
                env=zf_config.env(),
                capture_output=True,
                text=True,
            )
            if r.returncode != 0:
                raise RuntimeError(
                    f"check_flow failed for {selected_features} (rc={r.returncode}):\n{r.stdout}\n{r.stderr}"
                )

        non_w2_rows: list[dict[str, object]] = []
        w2_rows: list[dict[str, object]] = []
        for row in ctx.rows:
            va = int(str(row["va"]), 16)
            if va == W2_SITE_VA:
                w2_rows.append(row)
            else:
                non_w2_rows.append(row)

        raw_w2 = compute_w2_max(ctx.caves, non_w2_rows)
        eff_w2 = effective_w2_end(raw_w2)

        if eff_w2 > W2_STOCK_END:
            if len(w2_rows) != 1:
                raise ValueError(f"expected 1 W2 row for {selected_features}, got {len(w2_rows)}")
            expected_post = encode_w2_endpoint(eff_w2).hex()
            if w2_rows[0]["post"] != expected_post:
                raise ValueError(
                    f"W2 endpoint mismatch for {selected_features}: "
                    f"computed 0x{eff_w2:X} ({expected_post}) != compose ({w2_rows[0]['post']})"
                )
        else:
            if w2_rows:
                raise ValueError(f"unexpected W2 row when raw_w2=0x{raw_w2:X} for {selected_features}")

        records = [row_to_xor_record(r) for r in non_w2_rows]
        records.sort(key=lambda r: int(r[0], 16))
        return records, raw_w2, str(trace["sha256"])


def check_disjoint_spans(spans: list[tuple[int, int]], label: str) -> None:
    """Assert that a list of half-open `[start, end)` byte intervals contains zero overlaps."""
    spans_sorted = sorted(spans)
    for (a0, a1), (b0, b1) in zip(spans_sorted, spans_sorted[1:]):
        if a1 > b0:
            raise ValueError(f"OVERLAP in {label}: [0x{a0:X}, 0x{a1:X}) vs [0x{b0:X}, 0x{b1:X})")


def build_af_variant_records(
    stock_eg: bytes,
    weights_dir: Path,
    weights_root: Path,
    slot_def: dict[str, object],
    var_def: dict[str, object],
) -> tuple[list[tuple[int, bytes, bytes]], str, int]:
    """Validate an upstream AF model file using exact f33.py PCNN/QDATA checks.

    Returns ([(va, stock_bytes, xor_mask_bytes), ...], file_sha256, total_patched_bytes).
    """
    fname = str(var_def["filename"])
    fpath = weights_dir / fname
    if not fpath.is_file():
        alt = weights_root / fname
        if alt.is_file():
            fpath = alt
    if not fpath.is_file():
        raise FileNotFoundError(f"missing AF model weight file: {fpath}")
    data = fpath.read_bytes()
    file_sha = sha256_hex(data)
    kind = str(slot_def["kind"])

    if kind == "pcnn":
        nor = int(slot_def["nor_va"])  # type: ignore[arg-type]
        hoff = int(slot_def["hoff"])  # type: ignore[arg-type]
        plen = int(slot_def["plen"])  # type: ignore[arg-type]
        zslot = int(slot_def["z8m1_slot"])  # type: ignore[arg-type]
        zmodel = int(var_def["z8m1_model"])  # type: ignore[arg-type]

        head = data[:64]
        magic, ver, fslot, _, flen, fcrc, sub, word, fmodel = struct.unpack_from("<4sIIIIIIII", head)
        if (
            magic != b"Z8M1"
            or ver != 1
            or fslot != zslot
            or flen != plen
            or sub != 0
            or word != hoff
            or fmodel != zmodel
            or len(data) != 64 + plen
            or crc32_u32(data[64:]) != fcrc
            or crc32_u32(head[:0x3C]) != struct.unpack_from("<I", head, 0x3C)[0]
        ):
            raise ValueError(f"Z8M1 container check failed for {fname}")

        nor_off = va_to_eg_offset(nor)
        stock_cont = stock_eg[nor_off : nor_off + hoff + plen]
        if (
            stock_cont[:8] != b"PCNNP\0\0\0"
            or struct.unpack_from("<I", stock_cont, 0x18)[0] != hoff
            or struct.unpack_from("<I", stock_cont, 0x20)[0] != plen
        ):
            raise ValueError(f"stock PCNNP header mismatch at 0x{nor:X} for {fname}")

        stock_payload = stock_cont[hoff : hoff + plen]
        new_payload = data[64:]
        xor_bytes = bytes(a ^ b for a, b in zip(stock_payload, new_payload))
        return [(nor + hoff, stock_payload, xor_bytes)], file_sha, plen

    if kind == "qdata":
        nor = int(slot_def["nor_va"])  # type: ignore[arg-type]
        size = int(slot_def["size"])  # type: ignore[arg-type]
        head_crc = int(slot_def["head_crc"])  # type: ignore[arg-type]
        ranges = slot_def["ranges"]  # type: ignore[assignment]
        nor_off = va_to_eg_offset(nor)
        stock_cont = stock_eg[nor_off : nor_off + size]
        if (
            len(data) != size
            or crc32_u32(data[:0x40]) != head_crc
            or crc32_u32(stock_cont[:0x40]) != head_crc
            or data[4:14] != b"XM6NeuPro\0"
            or stock_cont[4:14] != b"XM6NeuPro\0"
        ):
            raise ValueError(f"QDATA container check failed for {fname}")

        covered = bytearray(size)
        records: list[tuple[int, bytes, bytes]] = []
        total_bytes = 0
        for a, n in ranges:  # type: ignore[union-attr]
            if a + n > size or any(covered[a : a + n]):
                raise ValueError(f"QDATA invalid range 0x{a:X}+0x{n:X} for {fname}")
            covered[a : a + n] = b"\1" * n
            old = stock_cont[a : a + n]
            new = data[a : a + n]
            xor_bytes = bytes(x ^ y for x, y in zip(old, new))
            records.append((nor + a, old, xor_bytes))
            total_bytes += n

        for i in range(size):
            if not covered[i] and data[i] != stock_cont[i]:
                raise ValueError(
                    f"QDATA {fname} differs from stock outside weight ranges at +0x{i:X}"
                )
        return records, file_sha, total_bytes

    raise ValueError(f"unknown AF slot kind {kind!r}")


def pack_af_zbin(records: list[tuple[int, bytes, bytes]]) -> bytes:
    """Pack AF variant records as compact binary XOR blob:
    [u32 count] + count * ([u64 va][u32 len][8B preimage_sha8][len B raw_xor_bytes])
    """
    out = bytearray()
    out.extend(struct.pack("<I", len(records)))
    for va, stock_bytes, xor_bytes in records:
        if len(stock_bytes) != len(xor_bytes) or len(xor_bytes) == 0:
            raise ValueError(f"invalid AF record at 0x{va:X}")
        pre8 = hashlib.sha256(stock_bytes).digest()[:8]
        out.extend(struct.pack("<QI", va, len(xor_bytes)))
        out.extend(pre8)
        out.extend(xor_bytes)
    return bytes(out)


def unpack_af_zbin(blob: bytes) -> list[tuple[int, int, bytes, bytes]]:
    """Decode a `.zbin` AF XOR blob packed by `pack_af_zbin()`, rejecting trailing garbage."""
    cursor = 0
    (count,) = struct.unpack_from("<I", blob, cursor)
    cursor += 4
    out: list[tuple[int, int, bytes, bytes]] = []
    for _ in range(count):
        va, length = struct.unpack_from("<QI", blob, cursor)
        cursor += 12
        pre8 = blob[cursor : cursor + 8]
        cursor += 8
        xor_bytes = blob[cursor : cursor + length]
        cursor += length
        out.append((va, length, pre8, xor_bytes))
    if cursor != len(blob):
        raise ValueError("trailing bytes in AF zbin")
    return out


def reconstruct_eg_from_banks(
    stock_eg: bytes,
    selected_optional_ids: list[str],
    bank_records: dict[str, list[tuple[str, int, str, str]]],
    bank_w2_max: dict[str, int],
    bank_glue_bit: dict[str, int | None],
    glue_records: dict[int, list[tuple[str, int, str, str]]],
    glue_w2_max: list[int],
    af_blobs: dict[tuple[str, str], bytes],
    af_selection: dict[str, str] | None = None,
) -> tuple[bytes, str]:
    """Reconstruct and seal EG bytes purely from base + selected optional banks + glue[mask] + AF slots + W2."""
    out = bytearray(stock_eg)
    active_ids = [BASE_BANK_ID] + [bid for bid in selected_optional_ids if bid != BASE_BANK_ID]
    glue_mask = 0
    raw_w2 = W2_STOCK_END
    all_records: list[tuple[str, int, str, str]] = []
    af_enabled = False

    for bid in active_ids:
        if bid == AF_BANK_ID:
            af_enabled = True
            continue
        all_records.extend(bank_records[bid])
        bit = bank_glue_bit[bid]
        if bit is not None:
            glue_mask |= 1 << bit
        elif bid != BASE_BANK_ID:
            raw_w2 = max(raw_w2, bank_w2_max[bid])

    all_records.extend(glue_records[glue_mask])
    raw_w2 = max(raw_w2, glue_w2_max[glue_mask])

    eff_w2 = effective_w2_end(raw_w2)
    spans: list[tuple[int, int]] = []

    for va_hex, size, old_sha16, mask_hex in all_records:
        va = int(va_hex, 16)
        off = va_to_eg_offset(va)
        if sha256_hex(stock_eg[off : off + size])[:16] != old_sha16:
            raise ValueError(f"preimage mismatch at {va_hex}")
        mask = bytes.fromhex(mask_hex)
        if len(mask) != size:
            raise ValueError(f"mask len mismatch at {va_hex}")
        for i, m in enumerate(mask):
            out[off + i] = stock_eg[off + i] ^ m
        spans.append((off, off + size))

    if af_enabled:
        sel = af_selection or {str(s["id"]): str(s["default_variant"]) for s in AF_SLOTS}
        for s in AF_SLOTS:
            sid = str(s["id"])
            vid = sel.get(sid, str(s["default_variant"]))
            if vid == "stock":
                continue
            for va, length, pre8, xor_bytes in unpack_af_zbin(af_blobs[(sid, vid)]):
                off = va_to_eg_offset(va)
                if hashlib.sha256(stock_eg[off : off + length]).digest()[:8] != pre8:
                    raise ValueError(f"AF preimage mismatch at {sid}/{vid} 0x{va:X}")
                for i, m in enumerate(xor_bytes):
                    out[off + i] = stock_eg[off + i] ^ m
                spans.append((off, off + length))

    if eff_w2 > W2_STOCK_END:
        w2_off = va_to_eg_offset(W2_SITE_VA)
        stock_ep = encode_w2_endpoint(W2_STOCK_END)
        if stock_eg[w2_off : w2_off + 8] != stock_ep:
            raise ValueError("stock W2 endpoint bytes mismatch at 0x41147D80")
        out[w2_off : w2_off + 8] = encode_w2_endpoint(eff_w2)
        spans.append((w2_off, w2_off + 8))

    check_disjoint_spans(spans, f"reconstruct({active_ids})")

    crc = binascii.crc_hqx(memoryview(out)[:-2], 0).to_bytes(2, "big")
    out[-2:] = crc
    if binascii.crc_hqx(out, 0) != 0:
        raise ValueError("sealed EG CRC-16 residue non-zero")
    data = bytes(out)
    return data, sha256_hex(data)


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        with tmp.open("wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


def sync_library(zf_mods: Path, library_dir: Path, tag: str | None, out_dir: Path, sappled: Path | None = None) -> None:
    """End-to-end sync driver: prove bank/AF orthogonality, pack `zf-mods-library.zfm`, and sync SAPP tools."""
    index_path = library_dir / "library.json"
    firmware_dir = zf_mods / "firmware"
    config_py = firmware_dir / "zfbuild/config.py"

    # Detect whether library_dir has a co-located public scripts root (zf-mods/scripts/library or staged release dir).
    candidate_merge_py = library_dir.parent / "merge.py"
    has_colocated_merge = candidate_merge_py.is_file()
    merge_py = candidate_merge_py if has_colocated_merge else (zf_mods / "scripts/merge.py")
    candidate_release_hashes = (
        library_dir.parents[1] / "RELEASE-HASHES.txt" if len(library_dir.parents) >= 2 else None
    )
    fallback_release_hashes = zf_mods / "RELEASE-HASHES.txt"
    if candidate_release_hashes is not None and candidate_release_hashes.is_file():
        release_hashes_path: Path | None = candidate_release_hashes
    elif fallback_release_hashes.is_file():
        release_hashes_path = fallback_release_hashes
    else:
        release_hashes_path = None

    for p in (index_path, config_py):
        if not p.is_file():
            raise FileNotFoundError(f"missing required zf-mods file: {p}")

    index_raw = index_path.read_bytes().replace(b"\r\n", b"\n")
    index_sha = sha256_hex(index_raw)
    index = json.loads(index_raw.decode("utf-8"))
    if index.get("schema") != "zf-mod-library/v2":
        raise ValueError(f"unexpected library schema: {index.get('schema')!r}")

    if has_colocated_merge:
        merge_vals = parse_python_assignments(merge_py, {"RELEASE", "INDEX_SHA256", "PACKAGE_SHA256"})
        merge_release = str(merge_vals["RELEASE"]).strip()
        merge_index_sha = str(merge_vals["INDEX_SHA256"]).strip()
        merge_pkg_shas = merge_vals["PACKAGE_SHA256"]
        assert isinstance(merge_pkg_shas, dict)
        effective_tag = tag or merge_release
        if index_sha != merge_index_sha:
            raise ValueError(
                f"library.json SHA-256 ({index_sha}) does not match merge.py INDEX_SHA256 ({merge_index_sha})"
            )
        for ver, expected_pkg_sha in merge_pkg_shas.items():
            if ver not in index["versions"] or index["versions"][ver]["package_sha256"] != expected_pkg_sha:
                raise ValueError(f"merge.py PACKAGE_SHA256 mismatch for {ver}")
    else:
        if not tag:
            if merge_py.is_file():
                merge_vals = parse_python_assignments(merge_py, {"RELEASE"})
                effective_tag = str(merge_vals["RELEASE"]).strip()
            else:
                raise ValueError("--tag is required when syncing from a staged --library-dir without merge.py")
        else:
            effective_tag = tag
        print(f"[NOTE] Syncing from staged --library-dir ({library_dir}) without co-located merge.py; tag={effective_tag}")

    # Load zfbuild.config & apply canonical build environment BEFORE importing firmware/mods!
    sys.path.insert(0, str(firmware_dir))
    from zfbuild import config as zf_config

    os.environ.update(zf_config.env())
    from zfbuild import context as zf_context

    # =========================================================================
    # PROOF 1: Exact 40/40 partition of library.json features in config.ORDER
    # =========================================================================
    lib_feat_by_id = {f["id"]: f for f in index["features"]}
    order = [f for f in zf_config.ORDER if f in lib_feat_by_id]
    feature_titles = dict(zf_config.FEATURES)
    seen_features: list[str] = []
    feature_to_bank: dict[str, str] = {}
    for b in BANK_DEFS:
        bid = str(b["id"])
        for fid in b["features"]:  # type: ignore[union-attr]
            if fid in feature_to_bank:
                raise ValueError(f"duplicate feature {fid} in banks {feature_to_bank[fid]} and {bid}")
            feature_to_bank[fid] = bid
            seen_features.append(fid)

    if set(seen_features) != set(order) or len(seen_features) != len(order):
        missing = sorted(set(order) - set(seen_features))
        extra = sorted(set(seen_features) - set(order))
        raise ValueError(f"bank partition mismatch vs library.json: missing={missing}, extra={extra}")

    if set(lib_feat_by_id.keys()) != set(order):
        raise ValueError("library.json feature IDs missing from config.ORDER")

    stock_eg = zf_config.STOCK_EG.read_bytes()
    if sha256_hex(stock_eg) != index["stock_eg_sha256"]:
        raise ValueError("STOCK_EG SHA-256 mismatch")

    base_def = next(b for b in BANK_DEFS if b["id"] == BASE_BANK_ID)
    glue_banks = [b for b in BANK_DEFS if b["glue_bit"] is not None]
    additive_non_af = [
        b for b in BANK_DEFS if b["glue_bit"] is None and not b["required"] and b["id"] != AF_BANK_ID
    ]
    selectable_banks = [b for b in BANK_DEFS if not b["required"]]
    glue_banks.sort(key=lambda b: int(b["glue_bit"]))  # type: ignore[arg-type]
    num_glue = len(glue_banks)
    num_glue_masks = 1 << num_glue
    full_glue_mask = num_glue_masks - 1
    num_selectable = len(selectable_banks)
    total_combos = 1 << num_selectable
    assert [b["glue_bit"] for b in glue_banks] == list(range(num_glue))
    assert num_glue == 6
    assert len(additive_non_af) == 1
    assert num_selectable == 8
    print(
        f"[PROOF 1 PASS] base-essentials ({len(base_def['features'])}) + {num_selectable} selectable banks "
        f"({num_glue} glue -> {num_glue_masks} masks, {len(additive_non_af) + 1} pure additive -> {total_combos} combos) "
        f"strictly partition all {len(order)}/{len(order)} features"
    )

    # =========================================================================
    # Build & validate all AF model binary XOR blobs across 7 NOR slots
    # =========================================================================
    total_af_variants = sum(len(s["variants"]) for s in AF_SLOTS)  # type: ignore[arg-type]
    print(f"Validating & packing all {total_af_variants} EXPEED 7 AF model variants across 7 NOR slots...")
    weights_dir = zf_config.AFMODELS_WEIGHTS
    weights_root = zf_config.AFMODELS_WEIGHTS_ROOT
    af_blobs: dict[tuple[str, str], bytes] = {}
    af_slots_header: list[dict[str, object]] = []
    af_entries: list[tuple[str, bytes]] = []
    af_default_spans: list[tuple[int, int]] = []
    af_all_variant_spans: dict[tuple[str, str], list[tuple[int, int]]] = {}
    af_default_total_recs = 0
    af_default_total_bytes = 0

    for s in AF_SLOTS:
        sid = str(s["id"])
        variants_meta: list[dict[str, object]] = []
        for v in s["variants"]:  # type: ignore[union-attr]
            vid = str(v["id"])
            recs, file_sha, patched_bytes = build_af_variant_records(stock_eg, weights_dir, weights_root, s, v)
            zbin = pack_af_zbin(recs)
            zbin_sha = sha256_hex(zbin)
            af_blobs[(sid, vid)] = zbin
            af_entries.append((f"af/{sid}/{vid}.zbin", zbin))
            spans = [(va_to_eg_offset(va), va_to_eg_offset(va) + len(xb)) for va, _, xb in recs]
            check_disjoint_spans(spans, f"af:{sid}/{vid}")
            af_all_variant_spans[(sid, vid)] = spans
            if v["is_default"]:
                af_default_spans.extend(spans)
                af_default_total_recs += len(recs)
                af_default_total_bytes += patched_bytes
            variants_meta.append(
                {
                    "id": vid,
                    "label": v["label"],
                    "filename": v["filename"],
                    "role": v["role"],
                    "best_for": v["best_for"],
                    "strengths": v["strengths"],
                    "tradeoffs": v["tradeoffs"],
                    "latency_delta": v["latency_delta"],
                    "source_author": v.get("source_author", ""),
                    "source_repo": v.get("source_repo", ""),
                    "is_default": bool(v["is_default"]),
                    "is_stock": False,
                    "file_sha256": file_sha,
                    "zbin_sha256": zbin_sha,
                    "records": len(recs),
                    "bytes_patched": patched_bytes,
                }
            )
            print(f"  af/{sid}/{vid:11s}: {len(recs):2d} rec, {patched_bytes:7,d} B, file={file_sha[:16]}...")

        # Append stock option for every slot
        variants_meta.append(
            {
                "id": "stock",
                "label": "Stock Nikon C 3.01 (Unmodified)",
                "filename": "",
                "role": "Stock Firmware Weights",
                "best_for": "Keeping Nikon's factory C 3.01 subject-detection weights for this slot",
                "strengths": "100% original factory behavior (0 bytes modified in this slot)",
                "tradeoffs": "No EXPEED 7 optimized model gain for this slot",
                "latency_delta": "0 ms (stock)",
                "source_author": "Nikon (Stock C 3.01)",
                "source_repo": "",
                "is_default": False,
                "is_stock": True,
                "file_sha256": "",
                "zbin_sha256": "",
                "records": 0,
                "bytes_patched": 0,
            }
        )
        af_slots_header.append(
            {
                "id": sid,
                "name": s["name"],
                "engine": s["engine"],
                "input_size": s["input_size"],
                "nor_va": int(s["payload_va"]),  # type: ignore[arg-type]
                "default_variant": s["default_variant"],
                "variants": variants_meta,
            }
        )

    check_disjoint_spans(af_default_spans, "af-default-all-7-slots")
    print(
        f"[PROOF AF PASS] All {total_af_variants} AF model variants validated (default 7 slots = {af_default_total_recs} recs, {af_default_total_bytes:,} B)"
    )

    # =========================================================================
    # Run live zfbuild.context.compose on all 64 glue masks (+ check_flow on 16 key corners) + additive banks
    # =========================================================================
    # 16 key corners cover all solo/paired interactions including shutter-shield (bit 4=16) & focus-spoof (bit 5=32):
    # 0 (min), 1 (photo), 2 (video), 3 (photo+video), 16 (shield), 31 (all except spoof),
    # 32 (spoof), 47 (all except shield), 48 (shield+spoof), 63 (all 6 glue banks).
    # The Setup rows depend on focus-lens (4), shield and spoof: 4, 20, 36, 52. The button functions on
    # controls-picctrl (8) with and without photo: 8, 9.
    check_flow_masks = {0, 1, 2, 3, 4, 8, 9, 16, 20, 31, 32, 36, 47, 48, 52, full_glue_mask}
    print(
        f"Composing {num_glue_masks} glue masks (00..{full_glue_mask:02d}, base-essentials [{len(base_def['features'])} features] ALWAYS present; "
        f"check_flow on {sorted(check_flow_masks)})..."
    )
    mask_rows: dict[int, list[tuple[str, int, str, str]]] = {}
    mask_sets: dict[int, set[tuple[str, int, str, str]]] = {}
    glue_w2_max: list[int] = [W2_STOCK_END] * num_glue_masks
    mask_shas: dict[int, str] = {}

    # Load & SHA-verify pinned link81 once (same check as zfbuild/compose.py) so all 64 masks reuse it cleanly.
    from mods.base_essentials import LINK81 as LINK81_SHA
    from zfbuild import donor as zf_donor
    link81_data = zf_donor.link81()
    if sha256_hex(link81_data) != LINK81_SHA:
        raise ValueError("pinned link81 SHA-256 mismatch vs mods.base_essentials.LINK81")

    mask_tasks: list[tuple[int, str, list[str], bool]] = []
    for m in range(num_glue_masks):
        feat_set: set[str] = set(base_def["features"])  # type: ignore[arg-type]
        for b in glue_banks:
            bit = int(b["glue_bit"])  # type: ignore[arg-type]
            if m & (1 << bit):
                feat_set.update(b["features"])  # type: ignore[arg-type]
        selected = [f for f in order if f in feat_set]
        mask_tasks.append((m, str(firmware_dir), selected, m in check_flow_masks))

    workers = min(10, os.cpu_count() or 4)
    print(f"  Using {workers} parallel worker processes for {num_glue_masks} masks...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        for m, recs, raw_w2, eg_sha in pool.map(_compose_mask_worker, mask_tasks):
            mask_rows[m] = recs
            mask_sets[m] = set(recs)
            glue_w2_max[m] = raw_w2
            mask_shas[m] = eg_sha
            flow_str = "check_flow=PASS" if m in check_flow_masks else "compose=OK"
            print(
                f"  mask {m:02d}: {len(mask_tasks[m][2]):2d} features, {len(recs):4d} recs, "
                f"w2_max=0x{raw_w2:X}, {flow_str}, eg={eg_sha}"
            )

    print("Composing pure additive banks solo...")
    bank_records: dict[str, list[tuple[str, int, str, str]]] = {}
    bank_w2_max: dict[str, int] = {}
    bank_glue_bit: dict[str, int | None] = {str(b["id"]): b["glue_bit"] for b in BANK_DEFS}  # type: ignore[misc]

    for b in additive_non_af:
        bid = str(b["id"])
        selected = [f for f in order if f in set(b["features"])]  # type: ignore[arg-type]
        recs, raw_w2, eg_sha = run_compose(
            zf_context, zf_config, firmware_dir, stock_eg, selected, "03.01.00", verify_flow=False
        )
        bank_records[bid] = recs
        bank_w2_max[bid] = raw_w2
        print(f"  bank {bid:18s}: {len(recs):4d} recs, w2_max=0x{raw_w2:X}, eg={eg_sha}")

    # Verify 33-afmodels solo matches our 7 default AF binary blobs bit-for-bit!
    af_compose_recs, af_w2, af_compose_sha = run_compose(
        zf_context, zf_config, firmware_dir, stock_eg, ["33-afmodels"], "03.01.00", verify_flow=False
    )
    bank_w2_max[AF_BANK_ID] = af_w2
    if af_w2 != W2_STOCK_END:
        raise ValueError(f"unexpected W2 use by 33-afmodels: 0x{af_w2:X}")
    af_recon_buf = bytearray(stock_eg)
    for s in AF_SLOTS:
        sid = str(s["id"])
        vid = str(s["default_variant"])
        for va, length, _, xb in unpack_af_zbin(af_blobs[(sid, vid)]):
            off = va_to_eg_offset(va)
            for i, m in enumerate(xb):
                af_recon_buf[off + i] = stock_eg[off + i] ^ m
    af_recon_buf[-2:] = binascii.crc_hqx(memoryview(af_recon_buf)[:-2], 0).to_bytes(2, "big")
    af_recon_sha = sha256_hex(bytes(af_recon_buf))
    if af_recon_sha != af_compose_sha:
        raise ValueError(f"default 7 AF zbin slots {af_recon_sha} != 33-afmodels compose {af_compose_sha}")
    print(f"  bank {AF_BANK_ID:18s}: {len(af_compose_recs):4d} recs, w2_max=0x{af_w2:X}, 7-slot zbin == compose ({af_compose_sha})")

    # =========================================================================
    # Factor base-essentials & glue-bank invariant rows vs mask-dependent glue tables
    # =========================================================================
    print(f"Factoring invariant rows for base-essentials + glue banks vs glue/mask_00..{full_glue_mask:02d}.json...")
    base_inv = sorted(
        set.intersection(*(mask_sets[m] for m in range(num_glue_masks))),
        key=lambda r: int(r[0], 16),
    )
    bank_records[BASE_BANK_ID] = base_inv
    bank_w2_max[BASE_BANK_ID] = glue_w2_max[0]
    print(f"  base {BASE_BANK_ID:18s}: {len(base_inv):4d} invariant recs, w2_max=0x{bank_w2_max[BASE_BANK_ID]:X}")

    for b in glue_banks:
        bid = str(b["id"])
        bit = int(b["glue_bit"])  # type: ignore[arg-type]
        with_bit = [m for m in range(num_glue_masks) if (m & (1 << bit)) != 0]
        without_bit = [m for m in range(num_glue_masks) if (m & (1 << bit)) == 0]
        common_with = set.intersection(*(mask_sets[m] for m in with_bit))
        any_without = set.union(*(mask_sets[m] for m in without_bit))
        invariant = sorted(common_with - any_without, key=lambda r: int(r[0], 16))
        bank_records[bid] = invariant
        bank_w2_max[bid] = glue_w2_max[1 << bit]
        print(f"  glue {bid:18s} (bit {bit}): {len(invariant):4d} invariant recs, w2_max=0x{bank_w2_max[bid]:X}")

    glue_records: dict[int, list[tuple[str, int, str, str]]] = {}
    for m in range(num_glue_masks):
        inv_union: set[tuple[str, int, str, str]] = set(bank_records[BASE_BANK_ID])
        for b in glue_banks:
            bit = int(b["glue_bit"])  # type: ignore[arg-type]
            if m & (1 << bit):
                inv_union.update(bank_records[str(b["id"])])
        if not inv_union.issubset(mask_sets[m]):
            raise ValueError(f"invariant union not subset of mask {m}")
        rem = sorted(mask_sets[m] - inv_union, key=lambda r: int(r[0], 16))
        glue_records[m] = rem
        print(f"  glue/mask_{m:02d}.json: {len(rem):4d} mask-dependent recs")

    # =========================================================================
    # PROOF 2: Zero byte overlaps across ALL 256/256 bank combinations AND ALL 16 AF variants!
    # =========================================================================
    bank_spans: dict[str, list[tuple[int, int]]] = {}
    for bid, recs in bank_records.items():
        spans = [(va_to_eg_offset(int(va, 16)), va_to_eg_offset(int(va, 16)) + sz) for va, sz, _, _ in recs]
        check_disjoint_spans(spans, f"bank:{bid}")
        bank_spans[bid] = spans
    bank_spans[AF_BANK_ID] = list(af_default_spans)

    glue_spans: dict[int, list[tuple[int, int]]] = {}
    for m, recs in glue_records.items():
        spans = [(va_to_eg_offset(int(va, 16)), va_to_eg_offset(int(va, 16)) + sz) for va, sz, _, _ in recs]
        check_disjoint_spans(spans, f"glue:mask_{m:02d}")
        glue_spans[m] = spans

    w2_span = (va_to_eg_offset(W2_SITE_VA), va_to_eg_offset(W2_SITE_VA) + 8)
    selectable_ids = [str(b["id"]) for b in selectable_banks]
    for combo in range(total_combos):
        chosen_opt = [selectable_ids[i] for i in range(num_selectable) if combo & (1 << i)]
        gmask = 0
        raw_w2 = W2_STOCK_END
        spans_all: list[tuple[int, int]] = list(bank_spans[BASE_BANK_ID])
        for bid in chosen_opt:
            spans_all.extend(bank_spans[bid])
            bit = bank_glue_bit[bid]
            if bit is not None:
                gmask |= 1 << bit
            else:
                raw_w2 = max(raw_w2, bank_w2_max[bid])
        spans_all.extend(glue_spans[gmask])
        raw_w2 = max(raw_w2, glue_w2_max[gmask])
        if effective_w2_end(raw_w2) > W2_STOCK_END:
            spans_all.append(w2_span)
        check_disjoint_spans(spans_all, f"combo={combo:03d} ({chosen_opt})")

    # Verify every single one of the 16 AF variants is disjoint from the full non-AF build
    full_non_af_spans: list[tuple[int, int]] = []
    for b in BANK_DEFS:
        bid = str(b["id"])
        if bid != AF_BANK_ID:
            full_non_af_spans.extend(bank_spans[bid])
    full_non_af_spans.extend(glue_spans[full_glue_mask])
    full_non_af_spans.append(w2_span)
    for (sid, vid), vspans in af_all_variant_spans.items():
        check_disjoint_spans(full_non_af_spans + vspans, f"full+af:{sid}/{vid}")
    print(f"[PROOF 2 PASS] 0 byte overlaps across ALL {total_combos}/{total_combos} bank combinations AND all {total_af_variants} AF model variants")

    # =========================================================================
    # PROOF 3: Reconstruct all 64 glue masks, full 03.01.00 EG, and stock-only packages
    # =========================================================================
    for m in range(num_glue_masks):
        chosen_opt = [str(b["id"]) for b in glue_banks if m & (1 << int(b["glue_bit"]))]  # type: ignore[arg-type]
        _, r_sha = reconstruct_eg_from_banks(
            stock_eg, chosen_opt, bank_records, bank_w2_max, bank_glue_bit, glue_records, glue_w2_max, af_blobs
        )
        if r_sha != mask_shas[m]:
            raise ValueError(f"mask {m} reconstruction mismatch: {r_sha} != {mask_shas[m]}")
    print(f"[PROOF 3a PASS] All {num_glue_masks} glue masks (including mask 00 Minimum Mod) reconstruct bit-for-bit")

    expected_full_eg_00 = index["versions"]["03.01.00"]["eg_sha256"]
    _, full_eg_sha = reconstruct_eg_from_banks(
        stock_eg,
        selectable_ids,
        bank_records,
        bank_w2_max,
        bank_glue_bit,
        glue_records,
        glue_w2_max,
        af_blobs,
    )
    if full_eg_sha != expected_full_eg_00:
        raise ValueError(
            f"PROOF 3b FAILED: reconstructed full 03.01.00 EG SHA-256 {full_eg_sha} "
            f"!= official {expected_full_eg_00}"
        )
    print(f"[PROOF 3b PASS] Full build (base + all {num_selectable} banks + default 7 AF slots) 03.01.00 EG == {full_eg_sha}")

    if zf_config.STOCK_PACKAGE.is_file():
        stock_pkg = zf_config.STOCK_PACKAGE.read_bytes()
        if sha256_hex(stock_pkg) != index["stock_package_sha256"]:
            raise ValueError("STOCK_PACKAGE SHA-256 mismatch")
        full_w2_raw = max([glue_w2_max[full_glue_mask]] + [bank_w2_max[str(b["id"])] for b in additive_non_af])
        full_w2_eff = effective_w2_end(full_w2_raw)
        w2_mask_bytes = bytes(
            a ^ b for a, b in zip(encode_w2_endpoint(W2_STOCK_END), encode_w2_endpoint(full_w2_eff))
        )
        non_af_bank_ids = [str(b["id"]) for b in BANK_DEFS if b["id"] != AF_BANK_ID]
        for ver in sorted(index["versions"].keys()):
            target = index["versions"][ver]
            pkg_out = bytearray(stock_pkg)
            pkg_spans: list[tuple[int, int]] = []
            for bid in non_af_bank_ids:
                for va_hex, size, _, mask_hex in bank_records[bid]:
                    p0 = EG_START + va_to_eg_offset(int(va_hex, 16))
                    mbytes = bytes.fromhex(mask_hex)
                    for i, m in enumerate(mbytes):
                        pkg_out[p0 + i] = stock_pkg[p0 + i] ^ m
                    pkg_spans.append((p0, p0 + size))
            for va_hex, size, _, mask_hex in glue_records[full_glue_mask]:
                p0 = EG_START + va_to_eg_offset(int(va_hex, 16))
                mbytes = bytes.fromhex(mask_hex)
                for i, m in enumerate(mbytes):
                    pkg_out[p0 + i] = stock_pkg[p0 + i] ^ m
                pkg_spans.append((p0, p0 + size))
            for s in AF_SLOTS:
                sid = str(s["id"])
                vid = str(s["default_variant"])
                for va, length, _, xb in unpack_af_zbin(af_blobs[(sid, vid)]):
                    p0 = EG_START + va_to_eg_offset(va)
                    for i, m in enumerate(xb):
                        pkg_out[p0 + i] = stock_pkg[p0 + i] ^ m
                    pkg_spans.append((p0, p0 + length))
            if full_w2_eff > W2_STOCK_END:
                p0 = EG_START + va_to_eg_offset(W2_SITE_VA)
                for i, m in enumerate(w2_mask_bytes):
                    pkg_out[p0 + i] = stock_pkg[p0 + i] ^ m
                pkg_spans.append((p0, p0 + 8))
            for start, mask_hex in target["fields"]:
                mbytes = bytes.fromhex(mask_hex)
                for i, m in enumerate(mbytes):
                    pkg_out[start + i] = stock_pkg[start + i] ^ m
                pkg_spans.append((start, start + len(mbytes)))
            check_disjoint_spans(pkg_spans, f"stock-only-pkg:{ver}")
            actual_pkg_sha = sha256_hex(bytes(pkg_out))
            if actual_pkg_sha != target["package_sha256"]:
                raise ValueError(
                    f"PROOF 3c FAILED for {ver}: got {actual_pkg_sha} != {target['package_sha256']}"
                )
            print(f"[PROOF 3c PASS] Stock-only XOR package {ver} == {actual_pkg_sha}")

    # =========================================================================
    # PROOF 4: Direct live cross-checks against zfbuild.context.compose (parallelized)
    # =========================================================================
    mixed_checks: list[tuple[str, list[str]]] = [
        ("Minimum Mod + Fenestra (mask 00 alone, 10 features)", []),
        (
            "Focus Spoof standalone (mask 32, 11 features)",
            ["focus-spoof"],
        ),
        (
            "Photo + Focus/Lens + Controls/PicCtrl (26 features)",
            ["photo-shooting", "focus-lens", "controls-picctrl"],
        ),
        (
            "Video+Log + Shutter Shield + Focus Spoof + AF Models (23 features)",
            ["video-log", "shutter-shield", "focus-spoof", "af-models"],
        ),
        (
            "Photo + Focus/Lens + Focus Spoof + Shutter Shield + QWERTY + AF Models (24 features)",
            ["photo-shooting", "focus-lens", "focus-spoof", "shutter-shield", "qwerty-keyboard", "af-models"],
        ),
    ]
    p4_tasks: list[tuple[int, str, list[str], bool]] = []
    for idx, (_, chosen_opt) in enumerate(mixed_checks):
        feat_set = set(base_def["features"])  # type: ignore[arg-type]
        for b in BANK_DEFS:
            if b["id"] in chosen_opt:
                feat_set.update(b["features"])  # type: ignore[arg-type]
        selected_feats = [f for f in order if f in feat_set]
        p4_tasks.append((idx, str(firmware_dir), selected_feats, False))

    with concurrent.futures.ProcessPoolExecutor(max_workers=min(len(p4_tasks), workers)) as pool:
        for idx, _, _, live_sha in pool.map(_compose_mask_worker, p4_tasks):
            label, chosen_opt = mixed_checks[idx]
            _, recon_sha = reconstruct_eg_from_banks(
                stock_eg, chosen_opt, bank_records, bank_w2_max, bank_glue_bit, glue_records, glue_w2_max, af_blobs
            )
            if recon_sha != live_sha:
                raise ValueError(
                    f"PROOF 4 FAILED for {label}: reconstructed {recon_sha} != live compose {live_sha}"
                )
            print(f"[PROOF 4 PASS] Live check '{label}' == {recon_sha}")

    # =========================================================================
    # Build deterministic ZFMLIB02 container entries (NO duplicate banks/af-models.json!)
    # =========================================================================
    antirequisites = {str(k): str(v) for k, v in sorted(zf_config.ANTIREQUISITE_MODULES.items())}

    entries: list[tuple[str, bytes]] = [("library.json", index_raw)]
    banks_header: list[dict[str, object]] = []

    for b in BANK_DEFS:
        bid = str(b["id"])
        gbit = b["glue_bit"]
        is_req = bool(b["required"])
        b_feat_ids = list(b["features"])  # type: ignore[arg-type]
        b_feat_summaries = [
            {
                "id": fid,
                "title": feature_titles[fid],
                "records": lib_feat_by_id[fid]["records"],
                "bytes": lib_feat_by_id[fid]["bytes"],
            }
            for fid in order
            if fid in b_feat_ids
        ]
        b_antireqs = sorted(wlm for wlm, fid in antirequisites.items() if fid in b_feat_ids)

        if bid == AF_BANK_ID:
            # Backed dynamically by the 7 AF slots (`af/<slot>/<variant>.zbin`), avoiding 5.6 MB duplication!
            banks_header.append(
                {
                    "id": bid,
                    "name": b["name"],
                    "tagline": b["tagline"],
                    "description": b["description"],
                    "required": False,
                    "glue_bit": None,
                    "is_pure_additive": True,
                    "uses_af_slots": True,
                    "w2_max": bank_w2_max[bid],
                    "invariant_records": af_default_total_recs,
                    "invariant_bytes": af_default_total_bytes,
                    "sha256": "",
                    "features": b_feat_summaries,
                    "antirequisite_modules": b_antireqs,
                }
            )
        else:
            recs = bank_records[bid]
            inv_bytes = sum(r[1] for r in recs)
            payload = {
                "id": bid,
                "required": is_req,
                "glue_bit": gbit,
                "w2_max": bank_w2_max[bid],
                "records": [[va, sz, old_sha, mask_hex] for va, sz, old_sha, mask_hex in recs],
            }
            raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            b_sha = sha256_hex(raw)
            entries.append((f"banks/{bid}.json", raw))
            banks_header.append(
                {
                    "id": bid,
                    "name": b["name"],
                    "tagline": b["tagline"],
                    "description": b["description"],
                    "required": is_req,
                    "glue_bit": gbit,
                    "is_pure_additive": (gbit is None and not is_req),
                    "uses_af_slots": False,
                    "w2_max": bank_w2_max[bid],
                    "invariant_records": len(recs),
                    "invariant_bytes": inv_bytes,
                    "sha256": b_sha,
                    "features": b_feat_summaries,
                    "antirequisite_modules": b_antireqs,
                }
            )

    glue_records_counts: list[int] = [0] * num_glue_masks
    glue_bytes_counts: list[int] = [0] * num_glue_masks
    glue_sha256s: list[str] = [""] * num_glue_masks
    for m in range(num_glue_masks):
        recs = glue_records[m]
        glue_records_counts[m] = len(recs)
        glue_bytes_counts[m] = sum(r[1] for r in recs)
        payload = {
            "mask": m,
            "w2_max": glue_w2_max[m],
            "records": [[va, sz, old_sha, mask_hex] for va, sz, old_sha, mask_hex in recs],
        }
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        glue_sha256s[m] = sha256_hex(raw)
        entries.append((f"glue/mask_{m:02d}.json", raw))

    entries.extend(af_entries)

    versions_meta = {
        ver: {
            "package_sha256": info["package_sha256"],
            "eg_sha256": info["eg_sha256"],
        }
        for ver, info in sorted(index["versions"].items())
    }
    if release_hashes_path is not None and release_hashes_path.is_file():
        release_hashes_text = release_hashes_path.read_text(encoding="utf-8")
    else:
        lines = [
            f"# QHXWL/zf-mods {effective_tag} · SHA-256 · Nikon Zf C 3.01",
            "# Build both targets with `python3 scripts/merge.py --all`, then run: shasum -a 256 -c RELEASE-HASHES.txt (or: python3 scripts/merge.py --check-hashes)",
            "# The stock file belongs in this directory. Generated files stay in build/.",
            f"{index['stock_package_sha256']}  Z_f_0301.bin",
        ]
        for ver in sorted(versions_meta.keys(), reverse=True):
            lines.append(f"{versions_meta[ver]['package_sha256']}  build/{ver}/Z_f_0301.bin")
        lines.append("# Decoded reference identities for maintainers")
        lines.append(f"# Stock EG    {index['stock_eg_sha256']}")
        for ver in sorted(versions_meta.keys(), reverse=True):
            lines.append(f"# {ver} EG    {versions_meta[ver]['eg_sha256']}")
        release_hashes_text = "\n".join(lines) + "\n"

    header_obj = {
        "schema": "zf-mod-banks/v2",
        "tag": effective_tag,
        "base_bank_id": BASE_BANK_ID,
        "index_sha256": index_sha,
        "stock_package_sha256": index["stock_package_sha256"],
        "stock_eg_sha256": index["stock_eg_sha256"],
        "versions": versions_meta,
        "banks": banks_header,
        "af_slots": af_slots_header,
        "glue_w2_max": glue_w2_max,
        "glue_records": glue_records_counts,
        "glue_bytes": glue_bytes_counts,
        "glue_sha256": glue_sha256s,
        "antirequisite_modules": antirequisites,
        "release_hashes_text": release_hashes_text,
        "w2_site_va": W2_SITE_VA,
        "w2_stock_end": W2_STOCK_END,
        "w2_limit": W2_LIMIT,
    }
    header_bytes = json.dumps(header_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")

    # Assemble deterministic ZFMLIB02 binary container.
    buf = bytearray()
    buf.extend(MAGIC)
    buf.extend(struct.pack("<I", len(header_bytes)))
    buf.extend(header_bytes)
    buf.extend(struct.pack("<I", len(entries)))

    total_raw = 0
    total_comp = 0
    for name, raw in entries:
        name_bytes = name.encode("utf-8")
        if len(name_bytes) > 0xFFFF:
            raise ValueError(f"entry name too long: {name}")
        raw_digest = hashlib.sha256(raw).digest()
        comp = zlib.compress(raw, level=ZLIB_LEVEL)
        buf.extend(struct.pack("<H", len(name_bytes)))
        buf.extend(name_bytes)
        buf.extend(struct.pack("<I", len(raw)))
        buf.extend(raw_digest)
        buf.extend(struct.pack("<I", len(comp)))
        buf.extend(comp)
        total_raw += len(raw)
        total_comp += len(comp)

    out_dir.mkdir(parents=True, exist_ok=True)
    container_path = out_dir / "zf-mods-library.zfm"
    container_bytes = bytes(buf)
    _atomic_write_bytes(container_path, container_bytes)
    container_sha = sha256_hex(container_bytes)

    # =========================================================================
    # PROOF 5: Sync & SHA-256-verify single-source-of-truth SAPP tools from zf-mods/scripts/sapp/
    # =========================================================================
    sapp_src_dir = zf_mods / "scripts/sapp"
    sapp_dst_dir = out_dir / "sapp"
    sapp_files = ("constants.py", "rev43_usb.py", "zf_sapp_usb.py", "eg-references.json")
    sapp_sha256: dict[str, str] = {}
    if not sapp_src_dir.is_dir():
        raise FileNotFoundError(f"missing zf-mods SAPP directory: {sapp_src_dir}")
    sapp_dst_dir.mkdir(parents=True, exist_ok=True)
    for fname in sapp_files:
        src_p = sapp_src_dir / fname
        if not src_p.is_file():
            raise FileNotFoundError(f"missing required SAPP source file: {src_p}")
        dst_p = sapp_dst_dir / fname
        if src_p.resolve() != dst_p.resolve():
            shutil.copy2(src_p, dst_p)
        if fname == "zf_sapp_usb.py" and os.name != "nt":
            os.chmod(dst_p, 0o755)
        src_sha = sha256_hex(src_p.read_bytes())
        dst_sha = sha256_hex(dst_p.read_bytes())
        if src_sha != dst_sha:
            raise ValueError(f"SAPP sync SHA-256 mismatch for {fname}: {dst_sha} != {src_sha}")
        sapp_sha256[fname] = dst_sha

    # The Wi-Fi region is an option of the app, not a mod bank: only its data file is copied.
    wifi_src = zf_mods / "scripts/library/options/44-wifi-region.json"
    wifi = json.loads(wifi_src.read_bytes())
    wifi_at = va_to_eg_offset(int(wifi["va"], 16))
    wifi_end = wifi_at + wifi["size"]
    if wifi["id"] in order or sha256_hex(stock_eg[wifi_at:wifi_end])[:16] != wifi["stock_sha16"]:
        raise ValueError("44-wifi-region.json does not fit this library")
    every_span = [*full_non_af_spans, *(s for spans in glue_spans.values() for s in spans),
                  *(s for spans in af_all_variant_spans.values() for s in spans)]
    if any(a < wifi_end and wifi_at < b for a, b in every_span):
        raise ValueError("44-wifi-region overlaps a mod")
    shutil.copy2(wifi_src, out_dir / "wifi-region.json")

    sappled_src = sappled
    if sappled_src is None:
        for cand in (sapp_src_dir / "SAPPLED.BIN", sapp_dst_dir / "SAPPLED.BIN"):
            if cand.is_file():
                sappled_src = cand.resolve()
                break
    if sappled_src is None or not sappled_src.is_file():
        raise FileNotFoundError(f"missing required SAPPLED.BIN (checked {sapp_src_dir} and {sapp_dst_dir}; pass --sappled)")
    sappled_dst = sapp_dst_dir / "SAPPLED.BIN"
    if sappled_src.resolve() != sappled_dst.resolve():
        shutil.copy2(sappled_src, sappled_dst)
    src_sha = sha256_hex(sappled_src.read_bytes())
    dst_sha = sha256_hex(sappled_dst.read_bytes())
    if src_sha != dst_sha:
        raise ValueError(f"SAPP sync SHA-256 mismatch for SAPPLED.BIN: {dst_sha} != {src_sha}")
    sapp_sha256["SAPPLED.BIN"] = dst_sha
    print(f"[PROOF 5 PASS] Synced & verified {len(sapp_sha256)} single-source SAPP files into {sapp_dst_dir}")

    meta_obj = {
        "format": MAGIC.decode("ascii"),
        "schema": "zf-mod-banks/v2",
        "tag": effective_tag,
        "base_bank_id": BASE_BANK_ID,
        "total_combinations": total_combos,
        "container_file": "zf-mods-library.zfm",
        "container_bytes": len(container_bytes),
        "container_sha256": container_sha,
        "raw_payload_bytes": total_raw,
        "compressed_payload_bytes": total_comp,
        "entry_count": len(entries),
        "index_sha256": index_sha,
        "stock_package_sha256": index["stock_package_sha256"],
        "stock_eg_sha256": index["stock_eg_sha256"],
        "versions": versions_meta,
        "banks": banks_header,
        "af_slots": af_slots_header,
        "glue_w2_max": [hex(v) for v in glue_w2_max],
        "glue_records": glue_records_counts,
        "glue_bytes": glue_bytes_counts,
        "antirequisite_modules": antirequisites,
        "sapp_files_sha256": sapp_sha256,
        "w2_site_va": hex(W2_SITE_VA),
        "w2_stock_end": hex(W2_STOCK_END),
        "w2_limit": hex(W2_LIMIT),
    }
    meta_path = out_dir / "library-meta.json"
    _atomic_write_bytes(meta_path, (json.dumps(meta_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))

    non_af_json_banks = sum(1 for b in BANK_DEFS if b["id"] != AF_BANK_ID)
    print(f"\nSynced ZFMLIB02 Minimum-Base ({len(base_def['features'])}) + {num_selectable}-Bank + {total_af_variants}-AF-Variant library {effective_tag}")
    print(f"  Banks:      1 required base + {num_selectable} selectable banks ({total_combos} combos) + 7 AF slots ({total_af_variants} binary XOR variants)")
    print(f"  Entries:    {len(entries)} (library.json + {non_af_json_banks} JSON banks + {num_glue_masks} glue masks + {total_af_variants} AF .zbin)")
    print(f"  Index SHA:  {index_sha}")
    print(f"  Container:  {container_path} ({len(container_bytes):,} B, raw {total_raw:,} B)")
    print(f"  Cont. SHA:  {container_sha}")
    print(f"  Metadata:   {meta_path}")


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments, re-exec into the pinned zfbuild venv if needed, and invoke `sync_library()`."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--zf-mods",
        type=Path,
        default=DEFAULT_ZF_MODS,
        help=f"Path to zf-mods repository (default: {DEFAULT_ZF_MODS})",
    )
    parser.add_argument(
        "--library-dir",
        type=Path,
        default=None,
        help="Path to frozen library directory (default: <zf-mods>/scripts/library)",
    )
    parser.add_argument(
        "--python",
        type=Path,
        default=DEFAULT_PYTHON,
        help=f"Python interpreter with zfbuild dependencies (default: {DEFAULT_PYTHON})",
    )
    parser.add_argument(
        "--tag",
        type=str,
        default=None,
        help="Release tag string (default: read RELEASE from <zf-mods>/scripts/merge.py)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUT_DIR})",
    )
    parser.add_argument(
        "--sappled",
        type=Path,
        default=None,
        help="Optional explicit path to SAPPLED.BIN (default: <zf-mods>/scripts/sapp/SAPPLED.BIN)",
    )
    args = parser.parse_args(argv)

    target_py = args.python.expanduser().resolve()
    current_py = Path(sys.executable).resolve()
    if target_py.is_file() and current_py != target_py and os.environ.get("ZF_SYNC_REEXEC") != "1":
        env = dict(os.environ)
        env["ZF_SYNC_REEXEC"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        reexec_argv = [str(target_py), str(Path(__file__).resolve()), *(argv if argv is not None else sys.argv[1:])]
        if os.name == "nt":
            return subprocess.call(reexec_argv, env=env)
        os.execve(str(target_py), reexec_argv, env)

    zf_mods = args.zf_mods.expanduser().resolve()
    library_dir = (args.library_dir.expanduser() if args.library_dir else (zf_mods / "scripts/library")).resolve()
    out_dir = args.out_dir.expanduser().resolve()
    sappled = args.sappled.expanduser().resolve() if args.sappled else None

    sync_library(zf_mods, library_dir, args.tag, out_dir, sappled=sappled)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
