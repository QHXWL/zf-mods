# Menu catalog / My Menu audit tool

Read-only trace of the Zf C3.01 My Menu and i-menu catalogs, plus the one safe
catalog-slot patch (C20/C25 in the quick Release-mode list).

```sh
# full model for one exact candidate EG
python3 -m tools.firmware.menu_audit.trace <candidate.eg.bin>
python3 -m tools.firmware.menu_audit.trace <candidate.eg.bin> --json

# verify the quick-release patch applies (does not write)
python3 -m tools.firmware.menu_audit.patch --image <mega.eg.bin> --check

# apply it to a new, non-overwriting output directory
python3 -m tools.firmware.menu_audit.patch --image <mega.eg.bin> \
  --out-dir /path/to/new-dir
```

`patch.py` refuses phase-1 (no C20/C25 donor rows) and any image whose
placeholders, C20/C25 rows or event tabs do not match the checked preimages.
It writes `zf-c301-menu-catalog.eg.bin` and `menu-catalog.receipt.json` with
the CRC-16 residue, changed windows and preserved item IDs.

## Model

* My Menu Add Items pages `0x3DD..0x3F5` are rendered from six 10-byte
  dispatch tables (counts `0x42A20D20`, pointers `0x42A20D40`).  A record is
  `u16 item_id, u16 catalog_id, u16 bucket_page, u16 target_page, u16 flags`;
  its runtime id is `0x1000*(group+1) | index`.
* A row can only be enrolled directly when it lives on one of the fixed bucket
  pages.  None of the new child rows does, so no Add Items catalog is patched.
* Persistence: `0x471C` selects `0x471D` (My Menu) or `0x471E` (Recently set
  items); each is a 40-byte (20 x `u16`) NVM-persisted list.
* i-menu photo `0x1D5` (54 rows) and movie `0x201` (39 rows) are packed row
  arrays with 4 B / 0 B slack respectively; appending requires relocation and a
  tile object, so they are treated as fixed.
* Quick Release-mode page `0x1B0` is the only free catalog surface: slots 4/5
  are stock `Disabled` placeholders and receive the already-wired C20/C25 rows
  and event tabs from page `0x86`.

See `docs/MENU-WIRING-AUDIT-2026-12-08.md` for the full evidence table.
