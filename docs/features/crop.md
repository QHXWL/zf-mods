<p align="right"><b>English</b> | <a href="crop.zh-CN.md">简体中文</a></p>

# Image areas and Auto DX crop

Status: 🟢 Eight-area picker, display framing, artwork, and Auto DX switches checked in computer tests. Never run on a real Nikon Zf in v0.2.0.

## What it does

This expands Photo **Choose image area** from Nikon's 4 stock choices to **8 areas**:

| Image area | Framing | RAW | JPEG |
| --- | --- | --- | --- |
| FX (stock) | 3:2 | 6064 × 4040 | 6048 × 4032 (L) |
| **APS-H (new)** | 3:2 | 4672 × 3120 | 4656 × 3104 (L), 3488 × 2328 (M), 2320 × 1552 (S) |
| DX (stock) | 3:2 | 3984 × 2656 active | Nikon stock sizes |
| **4:3 (32×24) (new, photo-only)** | 4:3 | 5392 × 4040 | 5376 × 4032 (L), 4032 × 3024 (M), 2688 × 2016 (S) |
| 1:1 (stock) | 1:1 | 4032 × 4032 active | Nikon stock sizes |
| 16:9 (stock) | 16:9 | 6048 × 3400 active | Nikon stock sizes |
| **2.39:1 (36×15) (new)** | 2.39:1 | 6064 × 2536 | 6048 × 2528 (L), 4528 × 1896 (M), 3024 × 1264 (S) |
| **65:24 (36×13) (new)** | 65:24 | 6064 × 2240 | 6048 × 2232 (L), 4528 × 1674 (M), 3024 × 1116 (S) |

It also adds an **Auto DX crop** switch (default **On**) to both the Photo and Video **Image area** menus. With it on, Nikon's normal behaviour applies: mounting a DX lens selects DX. With it off, a DX lens can be used with the full frame or your chosen area instead of being forced to DX.

## How you use it

Choose an area under **Photo shooting menu → Image area → Choose image area**. The same eight choices appear in the photo *i* menu and the Fn / Quick Action picker when image area is assigned there.

Toggle **Auto DX crop** under Photo or Video **Image area**. The two switches control the same setting. Changing it takes effect straight away, through Nikon's normal lens-change handling, without overwriting your saved image area.

## Design notes

The new areas update the RAW and JPEG sizing, the Live View and EVF framing (for example, EVF 1136 × 852 for 4:3, 1280 × 852 for APS-H, 1280 × 536 for 2.39:1, and 1280 × 472 for 65:24), playback, and thumbnail sizes — 65:24 thumbnails are raised to 352 × 130 so they stay above the minimum height. The four new areas also have 12 dedicated icons across the menus, Live View, and playback.

**4:3 is photo-only.** In Movie mode, the camera falls back cleanly to Nikon's stock Movie DX area.

**Auto DX crop** defaults to On, which is Nikon's stock behaviour. Turning it Off stops the camera forcing DX when a DX lens is mounted, and the change is passed through Nikon's normal lens-change handling straight away.

A DX lens may leave dark corners outside its image circle. Check the whole frame at both ends of the zoom range before relying on a larger area.

## Tested so far

Computer tests checked:

- The file sizes for all 8 areas, and their menu, Live View, and playback icons.
- 87 framing checks covering the areas, their display scaling, and their on-screen guides.
- All 8 Auto DX crop switches, including turning the setting back from Off to On.

## Still unknown

- No NEF or JPEG files have yet been captured from the new areas on this build.
- Movie-mode behaviour of APS-H, 2.39:1, and 65:24 is unverified.
- Real LCD and EVF framing, playback rendering, thumbnails, and EXIF tags still need a physical Zf.

See also [known limits](../known-limits.md).
