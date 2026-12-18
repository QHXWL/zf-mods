# c301_prores_stop — bounded ProRes RAW stop/finalization for Zf C3.01 (55ad3598)

Lane tool that bounds the unbounded waits in the PRRS stop/finalization path
of the release-correct video image

`55ad3598…` (`zf-fw/build/zf-c301-release-20261208/firmware-native-raw-grade-r10/zf-final-merged.eg.bin`,
lineage stock `bfc1ef4e` -> v2+lang `e4c9f54d` -> N-RAW `42cf724b` ->
Log3G10 `328cf259` -> video r10 `55ad3598`).

## What was wrong

In the PRRS event handler `F` (`0x40D244A4`, stock core, present in every
lineage incl. hardware-proven Variant M/F):

* three stop-path waits call the no-timeout event wait `0x40D31194`
  (bit2 writer-finalize `0x40D24A34`, bit3 writer-finalize `0x40D24B48`,
  finalize encoder-flush `0x40D25648`, object `0xA033098E0`, masks
  `0x80000` / `0x20000`) — if the encoder/writer/proxy side never posts,
  the PRRS task blocks forever at the end of the recording;
* the finalize queue drain `0x40D26644` loops on "queue non-empty" with
  no counter (contrast F's own 7500-pass failsafe at `0x40D255F4`).

The ProRes-specific hooks are *not* the problem in `55ad3598`: H1
(`0x40D24E50 -> 0x401EA7A0`) and H3 buffer-full Z8 parity (`0x40D2586C`)
are byte-identical to hardware-proven Variant M/fw4d.

## Fix

`apply_prores_stop_fix.py` (preimage-checked, refuses any other base):

* the three waits go through trampolines in the dead XIP RAWQ cave
  (`0x401FFE00..0x401FFF34`, unreferenced in `55ad3598`) and call the
  existing timeout wait `0x40D311F4` with `w3 = 60000` (ms, stock caller
  literals are 40/1000/30000/180000);
* `0x40D26644` branches to a bounded drain trampoline (shared
  7500-iteration budget, same three drain phases, same callbacks);
* EG CRC16 re-sealed. Output `b9815713…` from `55ad3598…` (see receipt).

## Run

```
python3 apply_prores_stop_fix.py            # writes out/zf-c301-prores-stop.eg.bin + receipt
python3 test_prores_stop_fix.py             # structural + emulated trampoline tests
```

Status: static/host-verified only. Emulator/hardware confirmation of a
ProRes RAW record->stop cycle is still required (plan in
`zf-fw/build/zf-c301-release-20261208/prores-stop-r1/REPORT.md`).
