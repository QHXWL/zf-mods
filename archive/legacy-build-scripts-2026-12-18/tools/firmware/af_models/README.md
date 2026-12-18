# zf_af_adapter.py — host-side Zf AF model validator / transcoder

Stdlib-only. Derives the Zf C3.01 slot table from the EG itself
(ResMap `0x0A02813270`, Span `0x0A02813180`, PCNNP headers, DSP-loader
immediates, ipu gates), verifies code anchors, then validates candidate
files per slot. `ACCEPT` means *byte-form fits the Zf slot* — it is not
a camera, QEMU, accuracy or latency claim.

```sh
# derived slot table only (works on stock EG and the v2 release EG)
python3 zf_af_adapter.py --eg <eg2110_030100.bi> --slots-only

# validate a models directory (flat, or ipu/ neupro_s/ arm64/ subdirs);
# exit 1 if any entry is REFUSE / REFUSE_NO_SLOT
python3 zf_af_adapter.py --eg <zf-v2-lang-030102.eg.bin> \
    --models-dir <optimized_models> --out load-plan.json

# transcode Z8M1 payloads to stock-format PCNNP containers
# (stock header + stock padding verbatim); refuses unless every
# present entry is ACCEPT and --out-dir is new/empty
python3 zf_af_adapter.py --eg <eg> --models-dir <stage> --out-dir <new-dir>
```

Rules enforced: Z8M1 magic/version/plen/hoff/header-CRC/payload-CRC,
exact EOF, SHA-256 pins for published filenames (`--no-pin` to skip),
QDATA stock size + `XM6NeuPro` magic + stock head-64 CRC, one variant
per slot, and refusal of models with no Zf slot (`BIRDNP`, `FACENP*`,
`LAND5MDL`, `FACEMDL_A1A`, `PCNNP770`).

Tests: `python3 -m unittest tests.firmware.test_af_models_adapter` from
the zf-mods root (synthetic-EG tests always run; real-EG tests skip if
the local inputs are absent).
