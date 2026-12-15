# Custom shutter sound from the card

[Feature index](<../../README.md>) · [简体中文](<shutter-sound.zh-CN.md>)

**Setup → Camera sounds → Shutter sound source** offers **Default** and **From card**. This changes the electronic shutter sound sample. The camera still decides when to play it and uses the usual sound and volume settings. The mechanical shutter’s physical noise is unchanged.

## Prepare the sound

1. Export a short **48 kHz, 16-bit stereo PCM** WAV. The file must have a standard 44-byte header, complete stereo samples and no extra chunks. Maximum total size is **65,536 bytes**, including the header. Aim for 0.30 seconds or less.
2. Save it as `SHUTTER.WAV` at the **root of the card** that the camera identifies as `A:`. The firmware looks only at `A:\SHUTTER.WAV`.
3. Select **From card**, enable the camera’s shutter sound and try an eligible shot. Return to **Default** to use Nikon’s sound.

If you have FFmpeg installed, this command converts the first 0.30 seconds of a recording. It leaves an existing output file untouched.

```sh
ffmpeg -n -i input.wav -t 0.30 -ar 48000 -ac 2 -c:a pcm_s16le -map_metadata -1 -fflags +bitexact SHUTTER.WAV
```

A missing, oversized or unsupported file falls back to Nikon’s sound. After fixing a failed load, select **From card** again or remount the card. A successful load is cached until restart, so power-cycle after replacing a working file.

[Pixel Shift](<pixelshift.md>) uses Nikon’s audio path even when a custom file is cached. Playback, timing and card access on a physical camera still need verification.
