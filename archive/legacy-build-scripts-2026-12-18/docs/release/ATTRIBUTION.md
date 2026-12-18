# Attribution and licences

This page points to the licence and notice texts that ship with the
release. It does not replace them.

## This project

- `LICENSE` — GNU AGPL version 3 or later for original project code.
- `LICENSE-CC-BY-NC-SA-4.0.txt` — CC BY-NC-SA 4.0 for original documentation,
  artwork and covered Fenestra material.
- `EXCEPTIONS.md` — commercial photography permission for covered CC material.
- `NOTICE.md` — project notice, upstream references, repository-content
  notes, and the no-warranty statement.
- `toolkit/NOTICE.md` — notice bundled with the toolkit files.
- Module notices under `modules/zf-battery/` and `modules/zf-topscreen/`
  apply to those modules.

## Upstream references

- **Fenestra / WonderLantern**: the `.wlm` modules are built against the
  Fenestra SDK headers, which are not included in this repository and
  retain their own licence and attribution. See `NOTICE.md`.
- **NikonFirmwarePatch (Z8) and z63patch (Z6III)**: credited in `NOTICE.md`
  as architecture and documentation references. Their camera-specific
  constants are not reused as Zf constants. Any file copied from those
  projects keeps its own licence obligations; check the file-level notices
  before redistributing.
- No rights to Nikon firmware, trademarks, or third-party materials are
  granted. This project is not affiliated with, authorised, or endorsed by
  Nikon Corporation or by the Fenestra authors.

## Release contents and exclusions

The toolkit and source archives contain no stock firmware, no modified
firmware images, no key material, no private repack inputs, no extracted
vendor executables, no device or card data, no build caches, and no
pre-armed activation files. A release directory additionally carries the
catalog candidate package under its research-suffixed name
(`Z_f_0301.fenestra-v2-compose-final-030102.research`, SHA-256
`88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa`) plus
the generated manifests and checksums. Users supply their own camera and
firmware. The full inclusion list is in
[Release manifest](RELEASE-MANIFEST.md).

## No warranty

The software is provided as-is, without warranty of any kind, as stated in
`LICENSE` and `NOTICE.md`. Firmware modules run with hardware privileges
and can cause data loss, card corruption, or camera malfunction. A
successful local or emulator test on one artifact is not a guarantee of
safe operation on any camera.
