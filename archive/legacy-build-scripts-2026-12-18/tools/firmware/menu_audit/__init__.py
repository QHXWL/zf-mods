"""Menu catalog / My Menu persistence audit for the Zf C3.01 candidates.

This package is read-only by default.  ``patch.py`` applies only the one
catalog extension that the stock structures make safe: the two hidden
``Disabled`` slots in the quick Release-mode list (page ``0x1B0``) are replaced
with the C20/C25 rows and their already-wired event tabs.  No item ID is
renumbered and no row count changes.

Nothing here edits a native lane or a module.  The audit reads the exact
candidate EG and reports:

* My Menu Add Items bucket pages ``0x3DD..0x3F9`` and their catalog IDs;
* the six per-menu dispatch tables at ``0x42A20D20`` / ``0x42A20D40``;
* the persisted My Menu list properties ``0x471C`` / ``0x471D`` / ``0x471E``;
* the i-menu catalogs ``0x1D5`` / ``0x201`` and their fixed row arrays.
"""
