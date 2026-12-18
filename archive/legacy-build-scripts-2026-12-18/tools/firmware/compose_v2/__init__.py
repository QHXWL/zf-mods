"""Compose-v2: sequential composite builder for the Zf C3.01 release root.

Fixed order: video-r10 root -> prores-stop -> battery-hud-r9 ->
[log-fixes, native-burst, hh-depth-sync, stills-areas pending] -> badges.

Entry points: ``compose_v2.build`` (builder + dry-run) and
``compose_v2.verify_v2`` (independent chain verifier).  Stage identities,
windows and conflicts live in ``compose_v2.stages``.
"""
