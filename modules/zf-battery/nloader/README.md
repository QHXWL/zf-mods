# Battery for NLoader

This foreground app reads the same BatteryCheckService percentage as the
zf-battery Fenestra module. It accepts two matching reads in the range 0–100.
It targets **Nikon Zf C 3.01** on the Zf build of NLoader. The readout is a
snapshot taken when the app opens. The shooting HUD still belongs to the
Fenestra module. NLoader's current Zf menu configuration reserves the
Fenestra module's HUD label slot and lacks a shooting-HUD service.

## Build

Build the NLoader CLI in its `tool/nloader` workspace with
`cargo build --locked --release`. From the zf-battery repository, run the
following with a new output path and an AArch64-capable Clang.

```sh
./nloader/build.sh build/nloader-zf-c301 /path/to/NLoader
```

## Install and open

1. Copy `APPS/BATTERY.NLB` to `NLOADER/APPS/BATTERY.NLB` on the card used by
   NLoader. The current Zf profile reads `A:\NLOADER\`.
2. Copy the generated `MANIFEST` to `NLOADER/MANIFEST` if the card has none.
   Otherwise, add the generated `zf-battery` entry to the existing file once.
3. Go to **Setup Menu → Apps → Battery** and select **Open application**.
   If the result row does not appear, return to the app list and reopen
   **Battery** to see the last result.

On the current Zf profile, the details screen reports
`Application exited (code N)`. Codes 1–100 are the battery percentage.
Code 101 represents 0%. Code 102 means the samples disagreed or were out
of range. A Zf profile with SDK native lists displays **Charge** directly.

## Host check

```sh
clang -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -I src -I /path/to/NLoader/sdk tests/test_nloader_battery.c \
  -o build/test_nloader_battery
./build/test_nloader_battery
```
