use serde::{Deserialize, Serialize};

use crate::constants::{
    EG_LABEL_LEN, EG_PAYLOAD_SIZE, EG_SIZE_WITH_CRC, STOCK_EG_PAYLOAD_SHA256, STOCK_EG_SHA256,
    VERSION_PREFIX, VERSION_RECORD_LEN, VERSION_SITES,
};
use crate::crypto::{crc16_xmodem, sha256_with_and_without_crc};
use crate::error::RepackError;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "mode", content = "version", rename_all = "snake_case")]
pub enum VersionMode {
    KeepExisting,
    SetCoherent(String),
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VersionSiteReading {
    pub offset: usize,
    pub offset_hex: String,
    pub va_or_lma: String,
    pub role: String,
    pub raw_text: String,
    pub version: Option<String>,
    pub valid_format: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EgInspection {
    pub file_size: usize,
    pub has_crc: bool,
    pub crc16_residue: Option<u16>,
    pub crc16_ok: bool,
    pub sha256_with_crc: String,
    pub payload_sha256: String,
    pub is_stock_eg: bool,
    pub version_sites: Vec<VersionSiteReading>,
    pub coherent_version: Option<String>,
}

/// Locked major.minor version prefix for Nikon Zf `C 3.01` updatable packages.
pub const LOCKED_C301_PREFIX: &str = "03.01.";

/// Validate strict 8-character `XX.YY.ZZ` format (ASCII digits and dots).
pub fn validate_version_str(v: &str) -> Result<(), RepackError> {
    let b = v.as_bytes();
    let ok = b.len() == 8
        && b[0].is_ascii_digit()
        && b[1].is_ascii_digit()
        && b[2] == b'.'
        && b[3].is_ascii_digit()
        && b[4].is_ascii_digit()
        && b[5] == b'.'
        && b[6].is_ascii_digit()
        && b[7].is_ascii_digit();
    if !ok {
        return Err(RepackError::InvalidVersion(v.to_string()));
    }
    Ok(())
}

/// Enforce the Nikon Zf `C 3.01` updatable version rule:
/// - Major.minor is strictly locked to `03.01.` (preserving compatibility with stock sibling modules).
/// - Patch `XX` must be in `01..=99` (`03.01.00` is rejected so every output package is an updatable `03.01.XX` build).
pub fn validate_updatable_c301_version(v: &str) -> Result<u8, RepackError> {
    validate_version_str(v)?;
    if !v.starts_with(LOCKED_C301_PREFIX) {
        return Err(RepackError::InvalidVersion(format!(
            "{v} (major.minor is locked to 03.01 for Nikon Zf C 3.01)"
        )));
    }
    let patch: u8 = v[6..8]
        .parse()
        .map_err(|_| RepackError::InvalidVersion(v.to_string()))?;
    if !(1..=99).contains(&patch) {
        return Err(RepackError::InvalidVersion(format!(
            "{v} (patch must be 01..99 so the firmware package is updatable)"
        )));
    }
    Ok(patch)
}

/// Format an updatable Nikon Zf `C 3.01` version string `03.01.XX` from patch `1..=99`.
pub fn format_c301_patch_version(patch: u8) -> Result<String, RepackError> {
    if !(1..=99).contains(&patch) {
        return Err(RepackError::InvalidVersion(format!("03.01.{patch:02}")));
    }
    Ok(format!("{LOCKED_C301_PREFIX}{patch:02}"))
}

/// Verify that `cand_eg` contains at least 1 functional byte modification relative to `stock_eg`
/// outside the three 12-byte `Ver.XX.YY.ZZ` records and trailing 2-byte CRC-16.
/// Prevents building an unmodded stock firmware with only a bumped version number.
pub fn has_functional_eg_modifications(stock_eg: &[u8], cand_eg: &[u8]) -> bool {
    if stock_eg.len() < EG_PAYLOAD_SIZE || cand_eg.len() < EG_PAYLOAD_SIZE {
        return false;
    }
    let in_version_site = |idx: usize| -> bool {
        VERSION_SITES
            .iter()
            .any(|s| idx >= s.offset && idx < s.offset + VERSION_RECORD_LEN)
    };
    for i in 0..EG_PAYLOAD_SIZE {
        if stock_eg[i] != cand_eg[i] && !in_version_site(i) {
            return true;
        }
    }
    false
}

/// Attempt to normalize a loose version string (e.g. `3.1.2`, `Ver.03.01.02`,
/// `ver.3.1.5`, `v3.1.4`, `03-01-02`, `030102`) into strict `XX.YY.ZZ` format.
///
/// Returns `Some(formatted)` if normalization yields a valid `XX.YY.ZZ` string
/// that differs from `input` (or if `input` was not already strictly valid).
pub fn suggest_formatted_version(input: &str) -> Option<String> {
    let trimmed = input.trim();
    if trimmed.is_empty() {
        return None;
    }

    // Strip common prefixes like "Ver.", "ver.", "v", "C ", "C"
    let mut s = trimmed;
    let lower = s.to_ascii_lowercase();
    if lower.starts_with("ver.") || lower.starts_with("ver ") {
        s = &s[4..];
    } else if lower.starts_with("ver") {
        s = &s[3..];
    } else if lower.starts_with('v') {
        s = &s[1..];
    } else if lower.starts_with("c ") {
        s = &s[2..];
    }
    let s = s.trim();

    // Case 1: Exactly 6 ASCII digits like "030102"
    if s.len() == 6 && s.bytes().all(|b| b.is_ascii_digit()) {
        let formatted = format!("{}.{}.{}", &s[0..2], &s[2..4], &s[4..6]);
        if formatted != input && validate_version_str(&formatted).is_ok() {
            return Some(formatted);
        }
        return None;
    }

    // Case 2: Separated into 3 numeric parts by '.', '-', '_', or whitespace
    let parts: Vec<&str> = s
        .split(['.', '-', '_', ' '])
        .filter(|p| !p.is_empty())
        .collect();
    if parts.len() == 3
        && parts
            .iter()
            .all(|p| !p.is_empty() && p.len() <= 2 && p.bytes().all(|b| b.is_ascii_digit()))
    {
        let a: u8 = parts[0].parse().ok()?;
        let b: u8 = parts[1].parse().ok()?;
        let c: u8 = parts[2].parse().ok()?;
        let formatted = format!("{a:02}.{b:02}.{c:02}");
        if formatted != input && validate_version_str(&formatted).is_ok() {
            return Some(formatted);
        }
    }

    None
}

/// Bump the patch digit of a strict `XX.YY.ZZ` version string by +0.0.1
/// (with carry into minor if ZZ == 99).
pub fn bump_version_patch(v: &str) -> Result<String, RepackError> {
    validate_version_str(v)?;
    let major: u8 = v[0..2]
        .parse()
        .map_err(|_| RepackError::InvalidVersion(v.to_string()))?;
    let minor: u8 = v[3..5]
        .parse()
        .map_err(|_| RepackError::InvalidVersion(v.to_string()))?;
    let patch: u8 = v[6..8]
        .parse()
        .map_err(|_| RepackError::InvalidVersion(v.to_string()))?;
    let (new_major, new_minor, new_patch) = if patch < 99 {
        (major, minor, patch + 1)
    } else if minor < 99 {
        (major, minor + 1, 0)
    } else if major < 99 {
        (major + 1, 0, 0)
    } else {
        return Err(RepackError::InvalidVersion(format!(
            "cannot bump maximum version {v}"
        )));
    };
    Ok(format!("{new_major:02}.{new_minor:02}.{new_patch:02}"))
}

/// Format directory label `eg2110_XXYYZZ.bi` (exact 16 bytes) for `XX.YY.ZZ`.
pub fn directory_label_for_version(v: &str) -> Result<String, RepackError> {
    validate_version_str(v)?;
    let compact = v.replace('.', "");
    let label = format!("eg2110_{compact}.bi");
    if label.len() != EG_LABEL_LEN {
        return Err(RepackError::InvalidVersion(v.to_string()));
    }
    Ok(label)
}

/// Format output EG filename `eg2110_XXYYZZ.eg.bin` for `XX.YY.ZZ`.
pub fn eg_filename_for_version(v: &str) -> Result<String, RepackError> {
    validate_version_str(v)?;
    let compact = v.replace('.', "");
    Ok(format!("eg2110_{compact}.eg.bin"))
}

pub fn read_version_sites(eg_bytes: &[u8]) -> Result<Vec<VersionSiteReading>, RepackError> {
    if eg_bytes.len() < EG_PAYLOAD_SIZE {
        return Err(RepackError::InvalidCandidateEg(format!(
            "EG image too small ({} bytes; expected {} or {} bytes)",
            eg_bytes.len(),
            EG_PAYLOAD_SIZE,
            EG_SIZE_WITH_CRC
        )));
    }
    let mut sites = Vec::with_capacity(VERSION_SITES.len());
    for spec in VERSION_SITES {
        let slice = &eg_bytes[spec.offset..spec.offset + VERSION_RECORD_LEN];
        let raw_text = String::from_utf8_lossy(slice).into_owned();
        let (version, valid_format) = if slice.starts_with(VERSION_PREFIX) {
            match std::str::from_utf8(&slice[4..]) {
                Ok(ver) if validate_version_str(ver).is_ok() => (Some(ver.to_string()), true),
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

pub fn coherent_version_from_sites(sites: &[VersionSiteReading]) -> Option<String> {
    let first = sites.first()?.version.as_ref()?;
    if sites.iter().all(|s| s.valid_format && s.version.as_deref() == Some(first.as_str())) {
        Some(first.clone())
    } else {
        None
    }
}

/// Inspect an EG image buffer (`79,144,343` B with CRC-16 or `79,144,341` B payload only).
pub fn inspect_eg_bytes(data: &[u8]) -> Result<EgInspection, RepackError> {
    let (payload, stored) = data.split_at(data.len().min(EG_PAYLOAD_SIZE));
    let (has_crc, crc, crc_residue) = match data.len() {
        EG_SIZE_WITH_CRC => (true, [stored[0], stored[1]], Some(crc16_xmodem(data))),
        EG_PAYLOAD_SIZE => (false, crc16_xmodem(data).to_be_bytes(), None),
        other => {
            return Err(RepackError::InvalidCandidateEg(format!(
                "expected {EG_SIZE_WITH_CRC} bytes (with CRC-16) or {EG_PAYLOAD_SIZE} bytes (payload only), got {other} bytes"
            )));
        }
    };

    let crc_ok = crc_residue.is_none_or(|residue| residue == 0);
    let (sha256_with_crc, payload_sha256) = sha256_with_and_without_crc(payload, &crc);
    let is_stock_eg =
        payload_sha256 == STOCK_EG_PAYLOAD_SHA256 && sha256_with_crc == STOCK_EG_SHA256;
    let version_sites = read_version_sites(payload)?;
    let coherent_version = coherent_version_from_sites(&version_sites);

    Ok(EgInspection {
        file_size: data.len(),
        has_crc,
        crc16_residue: crc_residue,
        crc16_ok: crc_ok,
        sha256_with_crc,
        payload_sha256,
        is_stock_eg,
        version_sites,
        coherent_version,
    })
}

/// Validate candidate EG, optionally repair a bad CRC-16/XMODEM if `fix_eg_crc` is true,
/// optionally apply a coherent 3-site version bump, and seal its CRC-16.
///
/// Returns `(sealed_eg_bytes, target_version, inspection_before, inspection_after, eg_crc_repaired)`.
pub fn prepare_candidate_eg(
    raw_eg: &[u8],
    version_mode: &VersionMode,
    fix_eg_crc: bool,
) -> Result<(Vec<u8>, String, EgInspection, EgInspection, bool), RepackError> {
    let before = inspect_eg_bytes(raw_eg)?;
    let mut eg_crc_repaired = false;
    if before.has_crc && !before.crc16_ok {
        if fix_eg_crc {
            eg_crc_repaired = true;
        } else {
            return Err(RepackError::InvalidCandidateEg(format!(
                "candidate EG CRC-16/XMODEM failed (residue 0x{:04X}); pass --fix-eg-crc (or enable Auto-fix bad EG CRC-16) to recompute",
                before.crc16_residue.unwrap_or(0)
            )));
        }
    }

    let mut sealed = Vec::with_capacity(EG_SIZE_WITH_CRC);
    sealed.extend_from_slice(&raw_eg[..EG_PAYLOAD_SIZE]);

    let target_version = match version_mode {
        VersionMode::KeepExisting => match &before.coherent_version {
            Some(v) => v.clone(),
            None => {
                let summary: Vec<String> = before
                    .version_sites
                    .iter()
                    .map(|s| format!("{}={:?}", s.offset_hex, s.raw_text))
                    .collect();
                return Err(RepackError::IncoherentVersionSites(summary.join(", ")));
            }
        },
        VersionMode::SetCoherent(ver) => {
            validate_version_str(ver)?;
            let mut record = [0u8; VERSION_RECORD_LEN];
            record[..4].copy_from_slice(VERSION_PREFIX);
            record[4..].copy_from_slice(ver.as_bytes());
            for spec in VERSION_SITES {
                sealed[spec.offset..spec.offset + VERSION_RECORD_LEN].copy_from_slice(&record);
            }
            ver.clone()
        }
    };

    // Append big-endian CRC-16/XMODEM and verify zero residue.
    let crc = crc16_xmodem(&sealed);
    sealed.extend_from_slice(&crc.to_be_bytes());
    let residue = crc16_xmodem(&sealed);
    if residue != 0 {
        return Err(RepackError::VerificationFailed(format!(
            "sealed candidate EG CRC-16 residue non-zero (0x{residue:04X})"
        )));
    }

    let after = inspect_eg_bytes(&sealed)?;
    if after.coherent_version.as_deref() != Some(target_version.as_str()) {
        return Err(RepackError::VerificationFailed(
            "candidate EG version sites failed post-update coherence check".to_string(),
        ));
    }

    Ok((sealed, target_version, before, after, eg_crc_repaired))
}
