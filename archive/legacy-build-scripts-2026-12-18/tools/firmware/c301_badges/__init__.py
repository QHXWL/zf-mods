"""C3.01 badge/icon lane.

Two checked bases are supported, by exact SHA-256 preimage:

* ``e4c9f54d...`` -- v2 + language EG (stock-driven chain head).  This lane
  installs the ZR Log3G10 tone badges there by stock descriptor reuse.
* ``55ad3598...`` -- verified native-RAW/video r10 EG on that chain
  (``stock-cli-video-r1`` preset ``video-research``).  The Log3G10
  descriptors, the quality-aware badge remapper and the 4K/6K artwork are
  already installed in that image; this lane verifies them byte-for-byte
  and refuses to change a compliant r10 image.

No virtual icon number is registered by this lane.  In particular the
isolated R3D lane's ``0x7120`` / ft7-slot serving is *not* installed:
regular RAW must show Log3G10 (tone badge ids ``0x0A7C``/``0x0A7D``),
never an R3D NE badge.
"""
