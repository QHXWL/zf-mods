# c301_persist — settings-persistence audit lane (Zf C3.01, v2 lineage)

Read-only audit tooling.  No firmware is built or modified.

- `registry.py` — Data Store group/descriptor parser for EG images
  (resolver `0x40FDBC88` model), ptr-collision scan, group-flag census,
  literal-pool scan, bank-aware DSID-construction (dormancy) scan,
  cave-window branch scan.
- `carriers.py` — carrier table: expected descriptor/ROM/flags for
  every custom+stock carrier, with v2-lineage status
  (`integrated-55ad` / `stock-only` / `phase1-only`).
- `model.py` — executable models of the shared CRC-8 carrier
  (`qm_decode/qm_store/qm_hydrate`, mirroring `merged/src/qmenu.S`)
  and the per-format Log carrier (`log_decode/log_store`, mirroring
  `c301_log/handlers.py`), including recording-latch refusal and
  malformed/foreign rejection.
- `audit.py` — CLI audit of one EG:
  `python3 -m c301_persist.audit --eg <path.eg.bin> [--json]`
  (exit 1 on registry mismatch).
- `test_persist.py` — unittest suite over e4c9f54d / 328cf259 /
  55ad3598 (skips missing images, never fakes):
  `python3 -m unittest c301_persist.test_persist -v`

Full findings: `zf-fw/build/zf-c301-release-20261208/persist-audit-r1/REPORT.md`.
