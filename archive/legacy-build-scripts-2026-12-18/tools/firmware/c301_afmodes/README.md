# c301_afmodes — Zf/Z8 subject-detection mode resolver

Host/static (read-only) resolver: mode → slot → ResID → Span → PCNN container,
derived from EG bytes (ResMap/Span parse + slot-dispatch word decode).

Findings (see af-modes-r1 REPORT in the zf-fw build tree):
Zf already exposes Airplanes (mode 6 → ResID 754) in photo/movie menus,
PTP and persistence — no enable patch needed. Trains (mode 7 → 770) is
Z8-only and blocked on Zf (no ResMap row, no Span, no `cmp #7`).

Tests: `python3 -m unittest discover -s tests` (8 tests; skips if EGs absent).
Inputs are read from the zf-fw tree by absolute path; nothing is modified.
