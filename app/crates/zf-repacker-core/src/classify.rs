use std::fs::{self, File};
use std::io::{BufReader, Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

use crate::constants::{
    BODY_OFFSET, BODY_SIZE, EG_PAYLOAD_SIZE, EG_SIZE_WITH_CRC, HEADER_DIGEST_END,
    HEADER_DIGEST_START, HEADER_TAIL_END, HEADER_TAIL_START, K8_SIZE, PACKAGE_MAGIC, PACKAGE_SIZE,
    STOCK_PACKAGE_SHA256, VERSION_PREFIX, VERSION_RECORD_LEN, VERSION_SITES,
};
use crate::crypto::{crc16_xmodem_update, lcg_tail, probe_key_json, sha256_file};
use crate::eg::{coherent_version_from_sites, validate_version_str, VersionSiteReading};
use crate::repack::check_header_reversed_32b;
use crate::sd::matches_zf_update_pattern;

/// High-level classification of any user-selected or dropped file/directory.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum DetectedFileKind {
    StockC301Package {
        sha256: String,
        rev32_ok: bool,
        lcg_tail_ok: bool,
    },
    CustomPackage {
        sha256: String,
        rev32_ok: bool,
        lcg_tail_ok: bool,
    },
    CandidateEg {
        file_size: usize,
        has_crc: bool,
        crc16_residue: Option<u16>,
        crc16_ok: bool,
        sha256: String,
        version_sites: Vec<VersionSiteReading>,
        coherent_version: Option<String>,
    },
    XorBodyStream,
    DigestSuffixK8,
    KeyJson,
    ComposeStageDir {
        eg_path: PathBuf,
    },
    EmptyDirectory,
    NonEmptyDirectory {
        has_zf_bin: bool,
        has_dcim: bool,
    },
    NotFound,
    Unknown {
        is_dir: bool,
        bytes: u64,
        note: String,
    },
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PathClassification {
    pub path: PathBuf,
    pub kind: DetectedFileKind,
    pub summary: String,
}

impl PathClassification {
    /// Human-readable short slot name for wrong-slot hints.
    pub fn display_kind(&self) -> &'static str {
        match &self.kind {
            DetectedFileKind::StockC301Package { .. } => "Stock C 3.01 Package",
            DetectedFileKind::CustomPackage { .. } => "Custom / Repacked Package",
            DetectedFileKind::CandidateEg { .. } => "Candidate EG Image",
            DetectedFileKind::XorBodyStream => "XOR Body Stream (107,819,653 B)",
            DetectedFileKind::DigestSuffixK8 => "K8 Digest Suffix (8 B)",
            DetectedFileKind::KeyJson => "Key JSON (AES-256-CTR + K8)",
            DetectedFileKind::ComposeStageDir { .. } => "Compose Stage Folder (development.eg.bin)",
            DetectedFileKind::EmptyDirectory => "Empty Directory",
            DetectedFileKind::NonEmptyDirectory { .. } => "Non-Empty Directory",
            DetectedFileKind::NotFound => "Missing Path",
            DetectedFileKind::Unknown { .. } => "Unrecognized File",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SiblingKeySlot {
    XorBodyStream,
    DigestSuffixK8,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SiblingKeyHint {
    pub target_slot: SiblingKeySlot,
    pub path: PathBuf,
    pub file_name: String,
}

/// Streaming CRC-16/XMODEM and SHA-256 over a file in a single 1 MiB pass.
fn crc16_and_sha256_file(path: &Path) -> std::io::Result<(u16, String)> {
    let file = File::open(path)?;
    let mut reader = BufReader::with_capacity(1024 * 1024, file);
    let mut buf = vec![0u8; 1024 * 1024];
    let mut crc: u16 = 0;
    let mut hasher = Sha256::new();
    loop {
        let n = reader.read(&mut buf)?;
        if n == 0 {
            break;
        }
        crc = crc16_xmodem_update(crc, &buf[..n]);
        hasher.update(&buf[..n]);
    }
    Ok((crc, hex::encode(hasher.finalize())))
}

fn read_eg_version_sites_from_file(path: &Path) -> std::io::Result<Vec<VersionSiteReading>> {
    let mut f = File::open(path)?;
    let mut sites = Vec::with_capacity(VERSION_SITES.len());
    for spec in VERSION_SITES {
        let mut buf = [0u8; VERSION_RECORD_LEN];
        f.seek(SeekFrom::Start(spec.offset as u64))?;
        f.read_exact(&mut buf)?;
        let raw_text = String::from_utf8_lossy(&buf).into_owned();
        let (version, valid_format) = if buf.starts_with(VERSION_PREFIX) {
            match std::str::from_utf8(&buf[4..]) {
                Ok(v) if validate_version_str(v).is_ok() => (Some(v.to_string()), true),
                _ => (None, false),
            }
        } else {
            (None, false)
        };
        sites.push(VersionSiteReading {
            offset: spec.offset,
            offset_hex: format!("0x{:08X}", spec.offset),
            va_or_lma: spec.va_or_lma.to_string(),
            role: spec.role.to_string(),
            raw_text,
            version,
            valid_format,
        });
    }
    Ok(sites)
}

/// Inspect any file or directory by size, magic (`42 06 01 F5`), SHA-256, JSON key
/// schema, EG length (`79,144,343` / `79,144,341`), stream length (`107,819,653`),
/// K8 length (`8`), or compose stage dir containing `development.eg.bin`.
///
/// Strictly never logs, prints, or stores any secret key material.
pub fn classify_path(path: &Path) -> PathClassification {
    let path_buf = path.to_path_buf();
    if !path.exists() {
        return PathClassification {
            path: path_buf,
            kind: DetectedFileKind::NotFound,
            summary: "Path does not exist".to_string(),
        };
    }

    if path.is_dir() {
        // 1. Compose stage dir containing development.eg.bin
        let dev_eg = path.join("development.eg.bin");
        if dev_eg.is_file() {
            if let Ok(m) = fs::metadata(&dev_eg) {
                let sz = m.len() as usize;
                if sz == EG_SIZE_WITH_CRC || sz == EG_PAYLOAD_SIZE {
                    return PathClassification {
                        path: path_buf,
                        kind: DetectedFileKind::ComposeStageDir {
                            eg_path: dev_eg.clone(),
                        },
                        summary: format!(
                            "Compose stage directory containing development.eg.bin ({sz} B)"
                        ),
                    };
                }
            }
        }

        // 2. Empty vs non-empty directory
        match fs::read_dir(path) {
            Ok(entries) => {
                let mut count = 0usize;
                let mut has_zf_bin = false;
                let mut has_dcim = false;
                for entry in entries.flatten() {
                    count += 1;
                    let name = entry.file_name().to_string_lossy().into_owned();
                    if matches_zf_update_pattern(&name) {
                        has_zf_bin = true;
                    }
                    if name.eq_ignore_ascii_case("DCIM") {
                        has_dcim = true;
                    }
                }
                if count == 0 {
                    return PathClassification {
                        path: path_buf,
                        kind: DetectedFileKind::EmptyDirectory,
                        summary: "Empty directory — ready for fresh output".to_string(),
                    };
                }
                let note = if has_zf_bin || has_dcim {
                    format!(
                        "Non-empty directory (SD card root candidate: zf_bin={has_zf_bin}, DCIM={has_dcim})"
                    )
                } else {
                    "Existing non-empty directory".to_string()
                };
                return PathClassification {
                    path: path_buf,
                    kind: DetectedFileKind::NonEmptyDirectory {
                        has_zf_bin,
                        has_dcim,
                    },
                    summary: note,
                };
            }
            Err(e) => {
                return PathClassification {
                    path: path_buf,
                    kind: DetectedFileKind::Unknown {
                        is_dir: true,
                        bytes: 0,
                        note: format!("Unreadable directory: {e}"),
                    },
                    summary: format!("Unreadable directory: {e}"),
                };
            }
        }
    }

    let meta = match fs::metadata(path) {
        Ok(m) => m,
        Err(e) => {
            return PathClassification {
                path: path_buf,
                kind: DetectedFileKind::Unknown {
                    is_dir: false,
                    bytes: 0,
                    note: format!("Unreadable file: {e}"),
                },
                summary: format!("Unreadable file: {e}"),
            };
        }
    };
    let size = meta.len();

    // Exact K8 digest suffix (8 bytes)
    if size as usize == K8_SIZE {
        return PathClassification {
            path: path_buf,
            kind: DetectedFileKind::DigestSuffixK8,
            summary: "8 B K8 digest suffix (local only; never logged)".to_string(),
        };
    }

    // Exact XOR body stream (107,819,653 bytes)
    if size as usize == BODY_SIZE {
        return PathClassification {
            path: path_buf,
            kind: DetectedFileKind::XorBodyStream,
            summary: "107,819,653 B XOR body stream (local only; never logged)".to_string(),
        };
    }

    // Candidate EG image (79,144,343 B with CRC or 79,144,341 B payload only)
    if size as usize == EG_SIZE_WITH_CRC || size as usize == EG_PAYLOAD_SIZE {
        let has_crc = size as usize == EG_SIZE_WITH_CRC;
        let (crc16_residue, crc16_ok, sha256) = match crc16_and_sha256_file(path) {
            Ok((r, sha)) => {
                if has_crc {
                    (Some(r), r == 0, sha)
                } else {
                    (None, true, sha)
                }
            }
            Err(_) => (None, !has_crc, String::new()),
        };
        let version_sites = read_eg_version_sites_from_file(path).unwrap_or_default();
        let coherent_version = coherent_version_from_sites(&version_sites);

        let crc_text = if !has_crc {
            "payload-only (CRC-16 auto-computed)"
        } else if crc16_ok {
            "CRC-16 PASS"
        } else {
            "CRC-16 INVALID"
        };
        let ver_text = match &coherent_version {
            Some(v) => format!("Ver.{v}"),
            None => "incoherent version sites".to_string(),
        };
        let summary = format!("{size} B EG | {crc_text} | {ver_text}");

        return PathClassification {
            path: path_buf,
            kind: DetectedFileKind::CandidateEg {
                file_size: size as usize,
                has_crc,
                crc16_residue,
                crc16_ok,
                sha256,
                version_sites,
                coherent_version,
            },
            summary,
        };
    }

    // Nikon Zf package (107,820,261 B + magic 42 06 01 F5)
    if size as usize == PACKAGE_SIZE {
        let mut header = [0u8; BODY_OFFSET];
        let header_ok = File::open(path)
            .and_then(|mut f| f.read_exact(&mut header))
            .is_ok();
        if header_ok && header[..4] == PACKAGE_MAGIC {
            let rev32_ok = check_header_reversed_32b(&header);
            let mut digest = [0u8; 20];
            digest.copy_from_slice(&header[HEADER_DIGEST_START..HEADER_DIGEST_END]);
            let lcg_tail_ok = lcg_tail(&digest) == header[HEADER_TAIL_START..HEADER_TAIL_END];
            if let Ok((_, sha256)) = sha256_file(path) {
                if sha256 == STOCK_PACKAGE_SHA256 {
                    return PathClassification {
                        path: path_buf,
                        kind: DetectedFileKind::StockC301Package {
                            sha256,
                            rev32_ok,
                            lcg_tail_ok,
                        },
                        summary:
                            "Official Stock Nikon Zf C 3.01 Package (107,820,261 B | SHA-256 + LCG OK)"
                                .to_string(),
                    };
                }
                return PathClassification {
                    path: path_buf,
                    kind: DetectedFileKind::CustomPackage {
                        sha256: sha256.clone(),
                        rev32_ok,
                        lcg_tail_ok,
                    },
                    summary: format!(
                        "Custom / Repacked Zf Package (107,820,261 B | LCG={} | SHA-256 {}…)",
                        if lcg_tail_ok { "OK" } else { "BAD" },
                        &sha256[..12]
                    ),
                };
            }
        }
    }

    // Small JSON file -> probe for key JSON fields (aes_key, ctr_iv, digest_suffix)
    if size > 0 && size <= 64 * 1024 {
        if let Ok(probe) = probe_key_json(path) {
            if probe.valid {
                return PathClassification {
                    path: path_buf,
                    kind: DetectedFileKind::KeyJson,
                    summary: "Valid Key JSON (AES-256 32 B + CTR IV 16 B + K8 8 B; in-memory only)"
                        .to_string(),
                };
            }
        }
    }

    PathClassification {
        path: path_buf,
        kind: DetectedFileKind::Unknown {
            is_dir: false,
            bytes: size,
            note: format!("Unrecognized file ({size} B)"),
        },
        summary: format!("Unrecognized file ({size} B)"),
    }
}

/// Given either a XOR body stream or K8 digest suffix path, check the same directory
/// for its sibling counterpart (`zf-digest-suffix.bin` or `zf-body-stream.bin`, or
/// an exact-size matching file by name).
pub fn discover_sibling_key_file(path: &Path) -> Option<SiblingKeyHint> {
    let parent = path.parent()?;
    let meta = fs::metadata(path).ok()?;
    let size = meta.len() as usize;

    if size == BODY_SIZE {
        // Look for sibling K8 (8 bytes)
        let preferred = parent.join("zf-digest-suffix.bin");
        if preferred.is_file()
            && fs::metadata(&preferred)
                .map(|m| m.len() as usize == K8_SIZE)
                .unwrap_or(false)
        {
            return Some(SiblingKeyHint {
                target_slot: SiblingKeySlot::DigestSuffixK8,
                file_name: "zf-digest-suffix.bin".to_string(),
                path: preferred,
            });
        }
        // Fallback: any 8-byte file with k8 / digest / suffix in name in same folder
        if let Ok(entries) = fs::read_dir(parent) {
            let mut candidates: Vec<PathBuf> = entries
                .flatten()
                .map(|e| e.path())
                .filter(|p| {
                    p.is_file()
                        && p != path
                        && fs::metadata(p)
                            .map(|m| m.len() as usize == K8_SIZE)
                            .unwrap_or(false)
                })
                .filter(|p| {
                    let lower = p
                        .file_name()
                        .unwrap_or_default()
                        .to_string_lossy()
                        .to_ascii_lowercase();
                    lower.contains("k8") || lower.contains("digest") || lower.contains("suffix")
                })
                .collect();
            candidates.sort();
            if let Some(found) = candidates.into_iter().next() {
                let file_name = found
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .into_owned();
                return Some(SiblingKeyHint {
                    target_slot: SiblingKeySlot::DigestSuffixK8,
                    path: found,
                    file_name,
                });
            }
        }
    } else if size == K8_SIZE {
        // Look for sibling XOR body stream (107,819,653 bytes)
        let preferred = parent.join("zf-body-stream.bin");
        if preferred.is_file()
            && fs::metadata(&preferred)
                .map(|m| m.len() as usize == BODY_SIZE)
                .unwrap_or(false)
        {
            return Some(SiblingKeyHint {
                target_slot: SiblingKeySlot::XorBodyStream,
                file_name: "zf-body-stream.bin".to_string(),
                path: preferred,
            });
        }
        if let Ok(entries) = fs::read_dir(parent) {
            let mut candidates: Vec<PathBuf> = entries
                .flatten()
                .map(|e| e.path())
                .filter(|p| {
                    p.is_file()
                        && p != path
                        && fs::metadata(p)
                            .map(|m| m.len() as usize == BODY_SIZE)
                            .unwrap_or(false)
                })
                .collect();
            candidates.sort();
            if let Some(found) = candidates.into_iter().next() {
                let file_name = found
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .into_owned();
                return Some(SiblingKeyHint {
                    target_slot: SiblingKeySlot::XorBodyStream,
                    path: found,
                    file_name,
                });
            }
        }
    }

    None
}

/// Format current UTC timestamp as `YYYYMMDD-HHMMSS` using std::time only.
pub fn utc_timestamp_compact() -> String {
    let secs = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0);
    format_unix_secs_compact(secs)
}

pub(crate) fn format_unix_secs_compact(unix_secs: u64) -> String {
    let days = (unix_secs / 86_400) as i64;
    let rem = unix_secs % 86_400;
    let hour = rem / 3600;
    let minute = (rem % 3600) / 60;
    let second = rem % 60;

    // Howard Hinnant's civil-from-days algorithm
    let z = days + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = (z - era * 146_097) as u64;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let y = (yoe as i64) + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let year = if m <= 2 { y + 1 } else { y };

    format!("{year:04}{m:02}{d:02}-{hour:02}{minute:02}{second:02}")
}

/// Build a guaranteed non-existing fresh output subfolder path:
/// `<parent>/zf-c301-<ver>-<YYYYMMDD-HHMMSS>` (with numeric suffix if needed).
pub fn suggest_fresh_output_dir(
    current_output: Option<&Path>,
    version: Option<&str>,
    fallback_parent: Option<&Path>,
) -> PathBuf {
    let parent = match current_output {
        Some(p) if !p.as_os_str().is_empty() => {
            if p.is_dir() {
                p.to_path_buf()
            } else if p.is_file() {
                p.parent()
                    .map(Path::to_path_buf)
                    .unwrap_or_else(|| PathBuf::from("."))
            } else {
                p.parent()
                    .filter(|par| !par.as_os_str().is_empty())
                    .map(Path::to_path_buf)
                    .unwrap_or_else(|| PathBuf::from("."))
            }
        }
        _ => fallback_parent
            .map(Path::to_path_buf)
            .or_else(|| std::env::current_dir().ok())
            .unwrap_or_else(|| PathBuf::from(".")),
    };

    let ver_clean = version
        .and_then(|v| {
            if validate_version_str(v).is_ok() {
                Some(v.to_string())
            } else {
                None
            }
        })
        .unwrap_or_else(|| "03.01.xx".to_string());
    let ts = utc_timestamp_compact();
    let base_name = format!("zf-c301-{ver_clean}-{ts}");

    let mut candidate = parent.join(&base_name);
    let mut idx = 1u32;
    while candidate.exists() {
        candidate = parent.join(format!("{base_name}-{idx}"));
        idx += 1;
    }
    candidate
}

/// An expected SHA-256 hash discovered from a `RELEASE-HASHES.txt` / `SHA256SUMS` file
/// or pasted directly by the user.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ExpectedHashMatch {
    pub sha256: String,
    pub target_name: Option<String>,
    pub source_file: Option<PathBuf>,
}

/// Extract a 64-character lowercase hex SHA-256 string from arbitrary user input
/// (plain hex, `sha256sum` line `<hex>  <file>`, or `SHA-256: <hex>`).
pub fn parse_expected_sha256_input(input: &str) -> Option<String> {
    for token in input.split(|c: char| !c.is_ascii_hexdigit()) {
        if token.len() == 64 && token.bytes().all(|b| b.is_ascii_hexdigit()) {
            return Some(token.to_ascii_lowercase());
        }
    }
    None
}

/// Parse a `RELEASE-HASHES.txt` / `SHA256SUMS` file into `(sha256, optional_filename)` entries.
pub fn parse_release_hashes_text(content: &str) -> Vec<(String, Option<String>)> {
    let mut out = Vec::new();
    for line in content.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        // Standard `sha256sum`: `<64-hex>  <filename>` or `<64-hex> *<filename>`
        let parts: Vec<&str> = trimmed.split_whitespace().collect();
        if parts.len() >= 2
            && parts[0].len() == 64
            && parts[0].bytes().all(|b| b.is_ascii_hexdigit())
        {
            let name = parts[1].trim_start_matches('*').to_string();
            out.push((parts[0].to_ascii_lowercase(), Some(name)));
            continue;
        }
        // Alternate `<filename>: <64-hex>` or `<filename> = <64-hex>`
        if let Some(hex_str) = parse_expected_sha256_input(trimmed) {
            let name = parts
                .first()
                .filter(|p| !p.eq_ignore_ascii_case(&hex_str))
                .map(|p| p.trim_end_matches([':', '=']).to_string());
            out.push((hex_str, name));
        }
    }
    out
}

/// Search beside `target_path` (and its parent directory) for `RELEASE-HASHES.txt` or
/// `SHA256SUMS` files matching either `target_path`'s filename or `Z_f_0301.bin`.
pub fn discover_release_hashes_near(target_path: &Path) -> Option<ExpectedHashMatch> {
    let target_fname = target_path
        .file_name()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_default();

    let mut search_dirs = Vec::new();
    if target_path.is_dir() {
        search_dirs.push(target_path.to_path_buf());
    }
    if let Some(p) = target_path.parent() {
        search_dirs.push(p.to_path_buf());
        if let Some(gp) = p.parent() {
            search_dirs.push(gp.to_path_buf());
        }
    }

    let candidate_names = [
        "RELEASE-HASHES.txt",
        "release-hashes.txt",
        "SHA256SUMS",
        "SHA256SUMS.txt",
        "sha256sums.txt",
    ];

    for dir in search_dirs {
        for cname in candidate_names {
            let hash_file = dir.join(cname);
            if !hash_file.is_file() {
                continue;
            }
            let Ok(text) = fs::read_to_string(&hash_file) else {
                continue;
            };
            let entries = parse_release_hashes_text(&text);
            if entries.is_empty() {
                continue;
            }
            // Prefer exact filename match, then Z_f_0301.bin, then first entry
            for (sha, name_opt) in &entries {
                if let Some(name) = name_opt {
                    let base = Path::new(name)
                        .file_name()
                        .unwrap_or_default()
                        .to_string_lossy();
                    if !target_fname.is_empty() && base.eq_ignore_ascii_case(&target_fname) {
                        return Some(ExpectedHashMatch {
                            sha256: sha.clone(),
                            target_name: Some(base.into_owned()),
                            source_file: Some(hash_file),
                        });
                    }
                }
            }
            for (sha, name_opt) in &entries {
                if let Some(name) = name_opt {
                    let base = Path::new(name)
                        .file_name()
                        .unwrap_or_default()
                        .to_string_lossy();
                    if base.eq_ignore_ascii_case("Z_f_0301.bin") {
                        return Some(ExpectedHashMatch {
                            sha256: sha.clone(),
                            target_name: Some(base.into_owned()),
                            source_file: Some(hash_file),
                        });
                    }
                }
            }
            let (sha, name_opt) = entries[0].clone();
            return Some(ExpectedHashMatch {
                sha256: sha,
                target_name: name_opt,
                source_file: Some(hash_file),
            });
        }
    }
    None
}

/// Non-secret discovery result from scanning sibling/parent folders of user-picked anchor paths.
#[derive(Debug, Clone, Default)]
pub struct NearbyDiscovery {
    pub stock_package: Option<PathBuf>,
    pub candidate_eg: Option<PathBuf>,
    pub xor_stream: Option<PathBuf>,
    pub k8_suffix: Option<PathBuf>,
    pub key_json: Option<PathBuf>,
    pub expected_hash: Option<ExpectedHashMatch>,
}

/// Scan bounded sibling/parent directories around user-supplied anchor paths to auto-fill
/// missing input slots (Stock package, Candidate EG, XOR stream, K8 suffix, Key JSON, and
/// `RELEASE-HASHES.txt`). Strictly checks file sizes/magic/schema and never stores secrets.
pub fn auto_discover_nearby_inputs(anchors: &[PathBuf]) -> NearbyDiscovery {
    let mut found = NearbyDiscovery::default();
    let mut dirs_to_scan: Vec<PathBuf> = Vec::new();
    let push_dir = |dirs: &mut Vec<PathBuf>, d: PathBuf| {
        if d.is_dir() && !dirs.contains(&d) {
            dirs.push(d);
        }
    };

    for anchor in anchors {
        if anchor.is_file() {
            if found.expected_hash.is_none() {
                found.expected_hash = discover_release_hashes_near(anchor);
            }
            if let Some(p) = anchor.parent() {
                push_dir(&mut dirs_to_scan, p.to_path_buf());
                if let Some(gp) = p.parent() {
                    push_dir(&mut dirs_to_scan, gp.to_path_buf());
                }
            }
        } else if anchor.is_dir() {
            if found.expected_hash.is_none() {
                found.expected_hash = discover_release_hashes_near(anchor);
            }
            push_dir(&mut dirs_to_scan, anchor.clone());
            if let Some(p) = anchor.parent() {
                push_dir(&mut dirs_to_scan, p.to_path_buf());
            }
        }
    }

    // Only scan immediate user-owned folders ("key-material", "keys", "stock", "firmware") —
    // never assume developer source trees exist on an end-user machine.
    let base_dirs = dirs_to_scan.clone();
    for d in base_dirs {
        for sub in ["key-material", "keys", "stock", "firmware"] {
            push_dir(&mut dirs_to_scan, d.join(sub));
        }
    }

    for dir in dirs_to_scan {
        let Ok(entries) = fs::read_dir(&dir) else {
            continue;
        };
        let mut paths: Vec<PathBuf> = entries.flatten().map(|e| e.path()).collect();
        paths.sort();

        for p in paths {
            if !p.is_file() {
                continue;
            }
            let Ok(meta) = fs::metadata(&p) else {
                continue;
            };
            let sz = meta.len() as usize;
            let name_lower = p
                .file_name()
                .unwrap_or_default()
                .to_string_lossy()
                .to_ascii_lowercase();

            if found.xor_stream.is_none() && sz == BODY_SIZE {
                found.xor_stream = Some(p);
                continue;
            }
            if found.k8_suffix.is_none()
                && sz == K8_SIZE
                && (name_lower.contains("k8")
                    || name_lower.contains("digest")
                    || name_lower.contains("suffix"))
            {
                found.k8_suffix = Some(p);
                continue;
            }
            if found.key_json.is_none()
                && sz > 0
                && sz <= 64 * 1024
                && name_lower.ends_with(".json")
                && probe_key_json(&p).map(|pr| pr.valid).unwrap_or(false)
            {
                found.key_json = Some(p);
                continue;
            }
            if found.candidate_eg.is_none()
                && (sz == EG_SIZE_WITH_CRC || sz == EG_PAYLOAD_SIZE)
                && (name_lower == "development.eg.bin" || name_lower.ends_with(".eg.bin"))
            {
                found.candidate_eg = Some(p);
                continue;
            }
            if found.stock_package.is_none() && sz == PACKAGE_SIZE {
                let c = classify_path(&p);
                if matches!(
                    c.kind,
                    DetectedFileKind::StockC301Package {
                        rev32_ok: true,
                        lcg_tail_ok: true,
                        ..
                    }
                ) {
                    found.stock_package = Some(p);
                }
            }
        }
    }

    // Fallback check for public stock Z_f_0301.bin (exact SHA-256 verified) in ~/Downloads
    // if not yet found in project/anchor directories. Never scans ~/Downloads for keys.
    if found.stock_package.is_none() {
        if let Some(home) = std::env::home_dir() {
            let downloads = home.join("Downloads");
            if let Ok(entries) = fs::read_dir(&downloads) {
                let mut paths: Vec<PathBuf> = entries.flatten().map(|e| e.path()).collect();
                paths.sort();
                for p in paths {
                    if !p.is_file() {
                        continue;
                    }
                    if fs::metadata(&p).map(|m| m.len() as usize == PACKAGE_SIZE).unwrap_or(false) {
                        let c = classify_path(&p);
                        if matches!(
                            c.kind,
                            DetectedFileKind::StockC301Package {
                                rev32_ok: true,
                                lcg_tail_ok: true,
                                ..
                            }
                        ) {
                            found.stock_package = Some(p);
                            break;
                        }
                    }
                }
            }
        }
    }

    found
}
