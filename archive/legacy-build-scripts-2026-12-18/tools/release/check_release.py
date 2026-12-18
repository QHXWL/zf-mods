#!/usr/bin/env python3
# Copyright (C) 2026 QHXWL
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Independently verify archives against the trusted source tree and build inputs."""
import argparse
import binascii
import hashlib
import io
import json
from pathlib import Path
import plistlib
import re
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
_VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9][A-Za-z0-9.-]*)?$")


def _read_version_file(path):
    version = path.read_text().strip()
    if not _VERSION_RE.match(version):
        raise ValueError(f"invalid reviewed version in {path}: {version!r}")
    return version


def reviewed_version(source_root=ROOT):
    """Single reviewed version source: tools/release/VERSION in the trusted tree.

    Fixture roots without a VERSION file fall back to this checker's own
    tree VERSION file (still the one reviewed source, never a literal).
    """
    path = Path(source_root) / "tools/release/VERSION"
    if path.is_file():
        return _read_version_file(path)
    own = ROOT / "tools/release/VERSION"
    if own.is_file():
        return _read_version_file(own)
    raise ValueError(f"reviewed version source not found: {path}")


def version_for_root(source_root):
    return reviewed_version(source_root)


def bundle_version(version):
    """macOS bundle version derived from the reviewed version (numeric part)."""
    return version.split("-", 1)[0]


VERSION = reviewed_version(ROOT)
PREFIX = "zf-c301-toolkit/"
STAMP = (2026, 1, 1, 0, 0, 0)
# Explicit reviewed toolkit document allowlist (not a suffix/directory rule).
# Root legal/entry files, the three retained legacy guides, and every file of
# the user-facing docs/release/ set. Keep in sync with source-allowlist.txt;
# expected_toolkit_names() fails closed on drift.
TOOLKIT_DOCS = {
    "LICENSE", "LICENSE-CC-BY-NC-SA-4.0.txt", "NOTICE.md", "EXCEPTIONS.md", "README.md", "CHANGELOG.md",
    "docs/RECOVERY.md", "docs/FEATURE-EVIDENCE.md", "docs/known-limits.md",
    "docs/release/ATTRIBUTION.md", "docs/release/BUILDING.md",
    "docs/release/CHANGELOG.md", "docs/release/FEATURE-MATRIX.md",
    "docs/release/KNOWN-LIMITS.md", "docs/release/MENU-MAP.md",
    "docs/release/MODE-TABLES.md", "docs/release/README.md",
    "docs/release/RECOVERY.md", "docs/release/RELEASE-MANIFEST.md",
    "docs/release/USING.md", "docs/release/VERIFYING.md",
}
# Explicit reviewed toolkit/presets inventory. A toolkit/ or presets/ file in
# the source allowlist that is not listed here fails closed instead of
# silently shipping (or silently not shipping) in the toolkit archive.
TOOLKIT_FILES = {
    "toolkit/NOTICE.md", "toolkit/README.md", "toolkit/patch.py", "toolkit/verify.py",
    "toolkit/zfpatch/__init__.py", "toolkit/zfpatch/builder.py",
    "toolkit/zfpatch/catalog.py", "toolkit/zfpatch/common.py",
    "toolkit/zfpatch/recipe.py",
    "presets/catalog.json",
    "presets/recipes/fenestra-v2-language.delta",
    "presets/recipes/fenestra-v2-language.json",
    "presets/recipes/fenestra-v2-video-phase1.delta",
    "presets/recipes/fenestra-v2-video-phase1.json",
    "presets/recipes/language-29-only.delta",
    "presets/recipes/language-29-only.json",
    "presets/recipes/fenestra-v2-compose-final.delta",
    "presets/recipes/fenestra-v2-compose-final.json",
}
CANDIDATE_STATUS = "local-draft-research-not-publishable"
MODULES = {
    "demo-zf": "c15a4ab59b8dc77a78f0b0212e2edb1914699680f84de244c252e1e721b1d5da",
    "hello-zf": "bfeed60b46eb7870aeefb2db99a52566da4d66300a756ed178febe72a2deb41d",
    "zf-battery": "5a3ffeed64ea15a780e202b50e06aef2d30d72fe9bcc8225e87299b97fb7d8a2",
    "zf-topscreen": "bdc983fcc0c8ff3a38c60cc684b4548fb1d78b26f45cd4ec8480a9e1f53c2cd0",
}

# --- Shipped-text content scan (independent of any archive manifest) -------
# Patterns flag disclosive values, not category mentions: shipped notices may
# name excluded categories ("no XOR stream is shipped") but must never carry
# an absolute local path, a token value, a token/private-input filename, or a
# concrete private-input flag argument. docs/release/ guides are held to a
# stricter bare-topic rule (with a same-line negation exemption, e.g.
# "Do not publish ..."), because that set is drafted topic-free.
_ABS_PATH = re.compile(r"(?<![\w.-])/(?:Users|home)/[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
_WIN_ABS_PATH = re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9][A-Za-z0-9._-]*\\")
_TEMP_PATH = re.compile(r"(?<![\w.-])/var/folders/[A-Za-z0-9_-]+/")
_TOKEN_HEX = re.compile(
    r"\b(?:k8|xor(?:[-\s_]?stream)?|stream(?:[-\s_]?key)?)\b[^\n]{0,48}?"
    r"(?:=|:|\s)\s*(?:0x)?[0-9a-fA-F]{32,}\b", re.I)
_TOKEN_FILE = re.compile(r"\b[\w.-]*(?:k8|xor)[\w.-]*\.(?:bin|dat|key|img)\b", re.I)
_FLAG_VALUE = re.compile(
    r"--(?:k8|stream|xor)(?:=|\s+)(?!`)(?:/[^\s`\"']+|[\w.-]+\.(?:bin|dat|key|img))", re.I)
_SNAND = re.compile(r"\bSNAND\b")
_STRICT_TOPIC = re.compile(r"\b(?:k8|xor|nvram|snand)\b|\bserial\s+number\b|private[- ]card", re.I)
_NEGATION = re.compile(r"\b(?:not|no|never|without)\b|do\s+not", re.I)
_TEXT_SUFFIXES = (".md", ".txt", ".json")


def _repo_name(name):
    return name.removeprefix(PREFIX)


def scan_text_member(name, text):
    """Raise if shipped text carries a local path or a private-input token."""
    repo = _repo_name(name)
    checks = (
        ("absolute local path", _ABS_PATH), ("absolute local path", _WIN_ABS_PATH),
        ("absolute local path", _TEMP_PATH), ("private token value", _TOKEN_HEX),
        ("private input filename", _TOKEN_FILE), ("private input flag value", _FLAG_VALUE),
        ("SNAND topic", _SNAND),
    )
    for label, pattern in checks:
        match = pattern.search(text)
        if match:
            raise ValueError(f"forbidden shipped content in {name}: {label}: {match.group(0)[:80]!r}")
    if repo.startswith("docs/release/"):
        for line in text.splitlines():
            match = _STRICT_TOPIC.search(line)
            if match and not _NEGATION.search(line):
                raise ValueError(
                    f"forbidden shipped content in {name}: private-input topic "
                    f"{match.group(0)!r} in a release guide (category-only wording required)")


_BINARY_SUFFIXES = (".bin", ".delta", ".wlm", ".png", ".webp", ".elf", ".eg", ".o",
                    ".dylib", ".so", ".a", ".zip")
_ABS_PATH_TOKEN = re.compile(
    r"(?<![\w.-])/(?:Users|home)/[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)+"
    r"|(?<![\w.-])/(?:private/)?var/folders/[^\s\"'`]+"
    r"|[A-Za-z]:\\Users\\[A-Za-z0-9][A-Za-z0-9._-]*(?:\\[A-Za-z0-9][A-Za-z0-9._-]*)+")


def normalize_provenance_bytes(name, data):
    """Replace absolute local paths in shipped JSON provenance with basenames.

    Only .json members are normalized (recipe provenance historically embedded
    an operator's absolute stock path; release-r5 shipped exactly that). The
    same function is used by the builder (before writing) and by this checker
    (to recompute expected member identities from the trusted tree), so the
    normalization is deterministic and idempotent on already-clean files.
    Archive members are still scanned raw first: a member that was not routed
    through this normalization is rejected as forbidden content.
    """
    if not _repo_name(name).endswith(".json"):
        return data
    text = data.decode("utf-8")

    def _basename(match):
        token = match.group(0)
        return re.split(r"[/\\]", token)[-1]

    return _ABS_PATH_TOKEN.sub(_basename, text).encode("utf-8")


def scan_archive_member(name, data, *, toolkit=False):
    """Scan one archive member's actual bytes (never its manifest's claims).

    Applies at any depth inside the archive (member names are prefix +
    repo-relative path), not only to top-level entries.
    """
    repo = _repo_name(name)
    suffixes = _TEXT_SUFFIXES + ((".py",) if toolkit and repo.startswith("toolkit/") else ())
    if repo.endswith(suffixes):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"shipped text member is not UTF-8: {name}")
        scan_text_member(name, text)
    elif repo.endswith(_BINARY_SUFFIXES):
        if b"/Users/" in data or b"\\Users\\" in data or b"/home/" in data or b"/var/folders/" in data:
            raise ValueError(f"forbidden shipped content in {name}: absolute local path bytes")
        if _SNAND.search(data.decode("latin-1")):
            raise ValueError(f"forbidden shipped content in {name}: SNAND topic bytes")
    # Other source-archive code (.py/.c/.S/.h outside toolkit/) is maintainer
    # source audited by allowlist + hash identity, not prose-scanned; the
    # toolkit archive scans its .py members above.


def scan_source_text(source_root, names):
    """Build-side mirror: scan trusted text files before an archive is written."""
    for name in names:
        repo = _repo_name(name)
        if repo.endswith(_TEXT_SUFFIXES) or repo.startswith(("docs/release/", "toolkit/")):
            path = Path(source_root) / repo
            if path.is_file():
                data = path.read_bytes()
                text = normalize_provenance_bytes(repo, data).decode("utf-8")
                scan_text_member(repo, text)


def validate_sha256sums(text, expected_names):
    """SHA256SUMS entries must be bare relative basenames, in expected order."""
    seen = []
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise ValueError(f"malformed SHA256SUMS line: {line[:80]!r}")
        path = match.group(2)
        if (path.startswith(("/", "\\")) or "/" in path or "\\" in path or ":" in path
                or path in (".", "..")):
            raise ValueError(f"SHA256SUMS path must be a relative basename: {path!r}")
        seen.append(path)
    if len(seen) != len(set(seen)):
        raise ValueError("duplicate SHA256SUMS path")
    if seen != list(expected_names):
        raise ValueError("SHA256SUMS paths differ from the verified artifacts")


def expected_toolkit_names(names):
    """Explicit reviewed toolkit inventory, or fail closed on drift."""
    names = set(names)
    if not any(n.startswith(("toolkit/", "presets/", "docs/release/")) for n in names):
        return {n for n in names if n in TOOLKIT_DOCS or n in TOOLKIT_FILES}
    unlisted = sorted(n for n in names
                      if n.split("/")[0] in ("toolkit", "presets") and n not in TOOLKIT_FILES)
    if unlisted:
        raise ValueError(f"toolkit/presets file not in explicit reviewed toolkit allowlist: {unlisted[0]}")
    missing = sorted((TOOLKIT_DOCS | TOOLKIT_FILES) - names)
    if missing:
        raise ValueError(f"explicit toolkit file missing from source allowlist: {missing[0]}")
    return {n for n in names if n in TOOLKIT_DOCS or n in TOOLKIT_FILES}


def reviewed_candidate_entries(source_root):
    catalog_path = Path(source_root) / "presets/catalog.json"
    catalog = json.loads(catalog_path.read_text())
    entries = []
    for preset in catalog.get("presets", []):
        if preset.get("status") == "buildable" and "output" in preset:
            entries.append({"id": preset["id"], "presets": [preset["id"]],
                            "output": preset["output"]})
    for combo in catalog.get("combinations", []):
        entries.append({"id": combo["id"], "presets": list(combo["presets"]),
                        "output": combo["output"]})
    return entries


CANDIDATE_STATUS_PUBLISHABLE = "publishable"


def qemu_gate_for_receipt(receipt_data, eg_sha256):
    """Validate a hash-bound QEMU gate record for one exact EG.

    The gate record (compose receipt) must itself claim publishable with a
    PASS boot gate bound to this EG's SHA-256.  Any mismatch fails closed;
    there is no bypass flag in the release path.
    """
    gate = receipt_data.get("qemu_boot_gate") or {}
    # Shape (a): compose receipt (status PASS_COMPOSITE_COMPLETE).
    # Shape (b): release gate record authored from later emulator evidence
    # (schema zf-c301-qemu-gate/v1, status PASS, non-empty evidence list) --
    # used when the emulator PASS landed after the compose build, so the
    # compose receipt itself still records the pre-gate BLOCKED state.
    compose_shape = receipt_data.get("status") == "PASS_COMPOSITE_COMPLETE"
    gate_record_shape = (receipt_data.get("schema") == "zf-c301-qemu-gate/v1"
                         and receipt_data.get("status") == "PASS"
                         and isinstance(gate.get("evidence"), list) and bool(gate["evidence"]))
    if (not (compose_shape or gate_record_shape)
            or receipt_data.get("publishable") is not True
            or gate.get("status") != "PASS"
            or gate.get("pass_for_sha256") != eg_sha256):
        raise ValueError(
            "QEMU gate receipt is not a PASS bound to this candidate EG "
            f"(expected pass_for_sha256={eg_sha256}, publishable=true, "
            "status=PASS_COMPOSITE_COMPLETE or a zf-c301-qemu-gate/v1 PASS record)")
    return {"status": "PASS", "pass_for_sha256": eg_sha256, "eg_sha256": eg_sha256}


def qemu_gate_from_path(path, eg_sha256):
    return qemu_gate_for_receipt(json.loads(Path(path).read_text()), eg_sha256)


def candidate_receipt(entry, data, publishable=False, qemu_gate=None):
    output = entry["output"]
    receipt = {
        "path": output["name"], "preset": entry["id"], "presets": list(entry["presets"]),
        "bytes": len(data), "sha256": digest(data),
        "eg_sha256": output["eg_sha256"], "eg_identity": output["eg_identity"],
        "status": CANDIDATE_STATUS_PUBLISHABLE if publishable else CANDIDATE_STATUS,
        "publishable": bool(publishable),
        "qemu_gates": "complete" if publishable else "incomplete",
    }
    if publishable:
        if not qemu_gate or qemu_gate.get("pass_for_sha256") != output["eg_sha256"]:
            raise ValueError("publishable candidate requires a hash-bound QEMU gate record")
        receipt["qemu_gate"] = qemu_gate
    return receipt


def check_bundle_version(plist_path, version):
    """Stale-resource check: app bundle version must derive from VERSION."""
    info = plistlib.loads(Path(plist_path).read_bytes())
    expected = bundle_version(version)
    if info.get("CFBundleVersion") != expected or info.get("CFBundleShortVersionString") != expected:
        raise ValueError(
            f"stale Mac app bundle version: expected {expected!r} from reviewed version {version!r}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return {"bytes": len(data), "sha256": digest(data)}


def approved_name(name):
    return bool(name and "\\" not in name and ":" not in name and
                all(part not in ("", ".", "..") for part in name.split("/")))


def check_zip(archive, expected, executable=()):
    names = archive.namelist()
    if len(names) != len(set(names)) or set(names) != set(expected):
        raise ValueError("unexpected, missing, or duplicate ZIP members")
    canonical = io.BytesIO()
    with zipfile.ZipFile(canonical, "w") as rebuilt:
        for name in expected:
            entry = archive.getinfo(name)
            mode = 0o100755 if name in executable else 0o100644
            if (not approved_name(name) or entry.date_time != STAMP or entry.create_system != 3
                    or entry.external_attr >> 16 != mode or entry.compress_type != zipfile.ZIP_DEFLATED):
                raise ValueError(f"unexpected ZIP member metadata: {name}")
            data = archive.read(entry)
            if identity(data) != expected[name]:
                raise ValueError(f"archive content mismatch: {name}")
            clean = zipfile.ZipInfo(name, STAMP)
            clean.create_system = 3
            clean.external_attr = mode << 16
            rebuilt.writestr(clean, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    archive.fp.seek(0)
    if canonical.getvalue() != archive.fp.read():
        raise ValueError("archive bytes differ from the canonical ZIP")


def check_source_archive(path, source_root=ROOT, *, toolkit=False):
    source_root = source_root.resolve()
    allowlist = source_root / "tools/release/source-allowlist.txt"
    names = [name for name in allowlist.read_text().splitlines() if name and name[0] not in "#!"]
    if len(names) != len(set(names)) or not all(map(approved_name, names)):
        raise ValueError("invalid trusted source inventory")
    names = sorted(expected_toolkit_names(names) if toolkit else names)
    files = {}
    for name in names:
        source = source_root / name
        if source.resolve() != source or not source.is_file():
            raise ValueError(f"missing or redirected trusted source: {name}")
        files[PREFIX + name] = identity(normalize_provenance_bytes(name, source.read_bytes()))
    kind = "toolkit" if toolkit else "source"
    manifest_name = PREFIX + kind + "-manifest.json"
    with zipfile.ZipFile(path) as archive:
        # Scan the archive's actual member bytes; the archive's own manifest
        # is never trusted for content (it is compared against the trusted
        # tree below, and a self-consistent manifest cannot smuggle text).
        for member in archive.namelist():
            if member != manifest_name:
                scan_archive_member(member, archive.read(member), toolkit=toolkit)
        raw_manifest = archive.read(manifest_name)
        expected_manifest = {"schema": f"zf-c301-{kind}-release/v1",
                             "version": version_for_root(source_root),
                             "files": [{"path": name.removeprefix(PREFIX), **item} for name, item in files.items()]}
        if json.loads(raw_manifest) != expected_manifest:
            raise ValueError(f"{kind} manifest differs from trusted source (stale resource)")
        check_zip(archive, {**files, manifest_name: identity(raw_manifest)})
    return {"status": "PASS", "members": len(files) + 1, "manifest_files": len(files),
            "sha256": digest(path.read_bytes())}


def check_card(path, startup_path):
    payload = struct.pack("<8sIII40x", b"FXCONF1\0", 0x005A0301, 1, 1)
    startup = payload + struct.pack("<I", binascii.crc32(payload))
    if startup_path.read_bytes() != startup:
        raise ValueError("unexpected startup bytes")
    expected = {}
    modules = {}
    with zipfile.ZipFile(path) as archive:
        for module, sha256 in MODULES.items():
            name = f"FENESTRA/{module}.wlm"
            modules[module] = {"bytes": archive.getinfo(name).file_size, "sha256": sha256}
            expected[name] = modules[module]
        expected["FENESTRA/STARTUP-ZF.0"] = identity(startup)
        for member in archive.namelist():
            scan_archive_member(member, archive.read(member))
        check_zip(archive, expected)
    return modules


def check_app_source(app, manifest, swift_sha, version=None):
    version = reviewed_version(ROOT) if version is None else version
    if manifest.get("version") != version:
        raise ValueError("stale Mac app manifest version (must match tools/release/VERSION)")
    check_bundle_version(app / "Contents/Info.plist", version)
    binary = app / "Contents/MacOS/ZfPatchBuilder"
    arch = subprocess.check_output(["lipo", "-archs", str(binary)], text=True).strip()
    if arch != "arm64":
        raise ValueError("unexpected app architecture")
    section = subprocess.check_output(["otool", "-s", "__TEXT", "__zf_source", str(binary)], text=True)
    _, marker, words = section.partition("Contents of (__TEXT,__zf_source) section\n")
    embedded = b"".join(int(word, 16).to_bytes(4, "little")
                        for line in words.splitlines() for word in line.split()[1:])
    if not marker or embedded != bytes.fromhex(swift_sha) or manifest.get("source_sha256") != swift_sha:
        raise ValueError("stale app executable or Swift source identity")
    signature = subprocess.run(["codesign", "-d", "--verbose=2", str(app)], capture_output=True,
                               text=True, check=True).stderr.splitlines()
    if "Signature=adhoc" not in signature:
        raise ValueError("unexpected Mac app signing identity")
    metadata = {"schema": "zf-c301-mac-builder/v1", "app": "ZfPatchBuilder.app", "architecture": "arm64",
                "minimum_macos": "12.0", "signing": "ad-hoc (not Developer ID, not notarized)"}
    if any(manifest.get(key) != value for key, value in metadata.items()) or not manifest.get("compiler"):
        raise ValueError("unexpected Mac app manifest metadata")
    subprocess.run(["codesign", "--verify", "--strict", str(app)], check=True)


def check_app(path, manifest_path, app, source_root):
    executable = "Contents/MacOS/ZfPatchBuilder"
    required = {executable, "Contents/Info.plist", "Contents/_CodeSignature/CodeResources"}
    source_root = source_root.resolve()
    approved = (source_root / "tools/release/source-allowlist.txt").read_text().splitlines()
    approved = {name for name in approved if name and name[0] not in "#!"}
    # Stale-resource check: bundled resources are exactly the explicit
    # reviewed TOOLKIT_FILES inventory, intersected with the trusted source.
    resource_names = set(TOOLKIT_FILES) & approved
    if resource_names != set(TOOLKIT_FILES):
        raise ValueError("trusted source toolkit inventory differs from the explicit reviewed inventory")
    expected = {}
    for name in sorted(required | {"Contents/Resources/" + name for name in resource_names}):
        member = app / name
        if member.resolve() != app.resolve() / name or not member.is_file():
            raise ValueError(f"missing or redirected app file: {name}")
        expected[name] = identity(member.read_bytes())
        if name.startswith("Contents/Resources/"):
            relative = name.removeprefix("Contents/Resources/")
            if expected[name] != identity((source_root / relative).read_bytes()):
                raise ValueError(f"stale app resource: {name}")
    actual = {member.relative_to(app).as_posix() for member in app.rglob("*") if member.is_file() or member.is_symlink()}
    if actual != set(expected):
        raise ValueError("unexpected files in trusted app")
    manifest = json.loads(manifest_path.read_bytes())
    swift_source = source_root / "macos/ZfPatchBuilder/main.swift"
    if manifest["files"] != [{"path": name, **item} for name, item in expected.items()]:
        raise ValueError("stale Mac app manifest")
    check_app_source(app, manifest, digest(swift_source.read_bytes()), version_for_root(source_root))
    prefix = "ZfPatchBuilder.app/"
    with zipfile.ZipFile(path) as archive:
        check_zip(archive, {prefix + name: item for name, item in expected.items()}, {prefix + executable})


def check_release(directory, source_root, trusted_app=None, qemu_gate_receipt=None):
    version = version_for_root(source_root)
    source_zip = f"zf-c301-toolkit-{version}-source.zip"
    toolkit_zip = f"zf-c301-toolkit-{version}.zip"
    card_zip = f"zf-c301-four-module-card-{version}.zip"
    base_artifacts = [source_zip, toolkit_zip, card_zip, "source-manifest.json",
                      "toolkit-manifest.json", "STARTUP-ZF.0"]
    app_artifacts = []
    if trusted_app is not None:
        app_artifacts = [f"zf-c301-mac-{version}.zip", "mac-app-manifest.json"]
    receipt_path = directory / "release.receipt.json"
    sums_path = directory / "SHA256SUMS.txt"
    present = {entry.name for entry in directory.iterdir()}
    # A candidate artifact, when present, must be exactly one reviewed
    # buildable catalog output (name + identity re-derived from the trusted
    # catalog and the file bytes, never from the receipt's own claims).
    candidate = None
    extra = present - {*base_artifacts, *app_artifacts, receipt_path.name, sums_path.name}
    if extra:
        if len(extra) != 1:
            raise ValueError("unexpected or missing release artifacts")
        candidate_name = next(iter(extra))
        matches = [e for e in reviewed_candidate_entries(source_root)
                   if e["output"]["name"] == candidate_name]
        if len(matches) != 1:
            raise ValueError(
                f"unexpected candidate artifact {candidate_name!r}: "
                "not the output name of a reviewed buildable preset/combination")
        data = (directory / candidate_name).read_bytes()
        output = matches[0]["output"]
        if len(data) != output["bytes"] or digest(data) != output["sha256"]:
            raise ValueError("candidate artifact differs from the reviewed catalog identity")
        # Publishable only when a hash-bound QEMU gate record for this exact
        # EG is supplied and validates; otherwise the draft derivation stands.
        gate = (qemu_gate_from_path(qemu_gate_receipt, output["eg_sha256"])
                if qemu_gate_receipt is not None else None)
        candidate = candidate_receipt(matches[0], data, publishable=gate is not None,
                                      qemu_gate=gate)
    elif qemu_gate_receipt is not None:
        raise ValueError("QEMU gate receipt supplied but release has no candidate artifact")
    artifact_names = base_artifacts + ([candidate["path"]] if candidate else []) + app_artifacts
    if present != {*artifact_names, receipt_path.name, sums_path.name}:
        raise ValueError("unexpected or missing release artifacts")
    for name, kind in ((source_zip, "source"), (toolkit_zip, "toolkit")):
        check_source_archive(directory / name, source_root, toolkit=kind == "toolkit")
        manifest = kind + "-manifest.json"
        with zipfile.ZipFile(directory / name) as archive:
            if (directory / manifest).read_bytes() != archive.read(PREFIX + manifest):
                raise ValueError(f"detached {manifest} differs from archive")
    modules = check_card(directory / card_zip, directory / "STARTUP-ZF.0")
    if trusted_app is not None:
        check_app(directory / app_artifacts[0], directory / "mac-app-manifest.json", trusted_app, source_root)
    receipt = json.loads(receipt_path.read_bytes())
    artifacts = [{"path": name, "sha256": digest((directory / name).read_bytes())} for name in artifact_names]
    expected_receipt = {
        "schema": "zf-c301-release-artifacts/v1", "version": version, "modules": modules,
        "card_layout": [f"FENESTRA/{module}.wlm" for module in MODULES] + ["FENESTRA/STARTUP-ZF.0"],
        "startup_files": ["FENESTRA/STARTUP-ZF.0"],
        "startup_config_sha256": digest((directory / "STARTUP-ZF.0").read_bytes()),
        "candidate": candidate,
        "release_status": "publishable" if candidate and candidate["publishable"] else "local-draft",
        "activation_note": "AUTO-only checked startup config; no pre-armed BOOT-ZF.FLAG is shipped.",
        "artifacts": artifacts,
    }
    if receipt != expected_receipt:
        raise ValueError("release receipt disagrees with verified draft artifacts")
    sums = [f"{item['sha256']}  {item['path']}" for item in artifacts]
    sums.append(f"{digest(receipt_path.read_bytes())}  {receipt_path.name}")
    validate_sha256sums(sums_path.read_text(), [item["path"] for item in artifacts] + [receipt_path.name])
    if sums_path.read_text() != "\n".join(sums) + "\n":
        raise ValueError("SHA256SUMS differs from verified artifacts")
    publishable = bool(candidate and candidate["publishable"])
    result = {"status": "PASS_PUBLISHABLE" if publishable else "PASS_LOCAL_DRAFT",
              "publishable": publishable, "verified_artifacts": artifact_names,
              "version": version, "candidate": candidate}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive_or_directory", type=Path)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--trusted-app", type=Path)
    parser.add_argument("--qemu-gate-receipt", type=Path,
                        help="hash-bound QEMU gate receipt for a publishable candidate")
    parser.add_argument("--toolkit", action="store_true")
    args = parser.parse_args()
    path = args.archive_or_directory
    if path.is_dir():
        result = check_release(path, args.source_root, args.trusted_app,
                               args.qemu_gate_receipt)
    else:
        result = check_source_archive(path, args.source_root, toolkit=args.toolkit)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
