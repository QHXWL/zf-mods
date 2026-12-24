use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use crate::constants::{
    AUTH_STATUS, BASE_VERSION, BODY_SIZE, EG_BODY_OFFSET, EG_LABEL_LEN,
    EG_LABEL_OFFSET, EG_SIZE_WITH_CRC, HEADER_DIGEST_END, HEADER_DIGEST_START, HEADER_REV_END,
    HEADER_REV_START, HEADER_TAIL_END, HEADER_TAIL_START, MODEL_NAME, PACKAGE_MAGIC, PACKAGE_SIZE,
    RECEIPT_SCHEMA, STOCK_BODY_SHA256, STOCK_EG_LABEL, STOCK_EG_SHA256, STOCK_PACKAGE_SHA256,
    TARGET_ID,
};
use crate::container::{inspect_body, ComponentInfo};
use crate::crypto::{
    crc16_xmodem, lcg_tail, sha256_file, sha256_hex, KeyMaterialInput, KeyMaterialMode,
    LoadedKeyMaterial,
};
use crate::eg::{
    directory_label_for_version, eg_filename_for_version, has_functional_eg_modifications,
    prepare_candidate_eg, validate_updatable_c301_version, VersionMode,
};
use crate::error::RepackError;
use crate::modlib::{seal_package, split_package};

#[derive(Debug, Clone)]
pub struct RepackRequest {
    pub stock_package_path: PathBuf,
    pub candidate_eg_path: PathBuf,
    pub key_material: KeyMaterialInput,
    pub version_mode: VersionMode,
    pub output_dir: PathBuf,
    pub fix_eg_crc: bool,
}

#[derive(Debug, Clone)]
pub struct ProgressEvent {
    pub step: u8,
    pub total_steps: u8,
    pub title: String,
    pub detail: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FileBinding {
    pub name: String,
    pub bytes: usize,
    pub sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OutputFileBinding {
    pub name: String,
    pub bytes: usize,
    pub sha256: String,
    pub readback_sha256_verified: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SensitiveInputBinding {
    pub mode: KeyMaterialMode,
    pub present: bool,
    pub sensitive: bool,
    pub local_only: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VersionSiteChange {
    pub offset_hex: String,
    pub va_or_lma: String,
    pub role: String,
    pub before: String,
    pub after: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RepackChecks {
    pub stock_package_size_magic_sha256: bool,
    pub header_reversed_32b: bool,
    pub stock_k8_digest: bool,
    pub stock_lcg_tail: bool,
    pub stock_body_sha256: bool,
    pub stock_components_and_body_crc16: bool,
    pub stock_eg_sha256: bool,
    pub candidate_eg_crc16: bool,
    pub version_sites_coherent: bool,
    pub rebuilt_components_and_body_crc16: bool,
    pub candidate_roundtrip_digest_and_tail: bool,
    pub disk_readback_sha256: bool,
    pub outer_authentication_applied: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ReceiptInputs {
    pub stock_package: FileBinding,
    pub candidate_eg: FileBinding,
    pub candidate_eg_input_had_crc: bool,
    pub key_material: SensitiveInputBinding,
    pub vendor_rsa_signing_material: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ReceiptOutputs {
    pub package: OutputFileBinding,
    pub eg: OutputFileBinding,
    pub plaintext_body_sha256: String,
    pub header_sha1_digest_hex: String,
    pub header_lcg_tail_hex: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RepackReceipt {
    pub schema: String,
    pub target: String,
    pub model: String,
    pub base_version: String,
    pub candidate_version: String,
    pub directory_label: String,
    pub status: String,
    pub flashable: bool,
    pub identical_to_stock_package: bool,
    pub eg_crc_repaired: bool,
    pub inputs: ReceiptInputs,
    pub outputs: ReceiptOutputs,
    pub version_sites: Vec<VersionSiteChange>,
    pub components: Vec<ComponentInfo>,
    pub checks: RepackChecks,
    pub safety_notices: Vec<String>,
}

#[derive(Debug, Clone)]
pub struct RepackResult {
    pub output_dir: PathBuf,
    pub package_path: PathBuf,
    pub eg_path: PathBuf,
    pub receipt_path: PathBuf,
    pub receipt: RepackReceipt,
}

pub(crate) fn ensure_safe_output_dir(output_dir: &Path) -> Result<(), RepackError> {
    if output_dir.exists() {
        if !output_dir.is_dir() {
            return Err(RepackError::RefusingOverwrite(output_dir.to_path_buf()));
        }
        let mut entries = fs::read_dir(output_dir).map_err(|source| RepackError::Io {
            path: output_dir.to_path_buf(),
            source,
        })?;
        if entries.next().is_some() {
            return Err(RepackError::RefusingOverwrite(output_dir.to_path_buf()));
        }
    }
    Ok(())
}

pub(crate) fn write_file_create_new(path: &Path, data: &[u8]) -> Result<(), RepackError> {
    if path.exists() {
        return Err(RepackError::RefusingOverwrite(path.to_path_buf()));
    }
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(|source| {
            if source.kind() == std::io::ErrorKind::AlreadyExists {
                RepackError::RefusingOverwrite(path.to_path_buf())
            } else {
                RepackError::Io {
                    path: path.to_path_buf(),
                    source,
                }
            }
        })?;
    file.write_all(data).map_err(|source| RepackError::Io {
        path: path.to_path_buf(),
        source,
    })?;
    file.sync_all().map_err(|source| RepackError::Io {
        path: path.to_path_buf(),
        source,
    })?;
    Ok(())
}

pub fn check_header_reversed_32b(raw: &[u8]) -> bool {
    if raw.len() < HEADER_REV_END {
        return false;
    }
    let head = &raw[..32];
    let rev = &raw[HEADER_REV_START..HEADER_REV_END];
    head.iter().rev().zip(rev.iter()).all(|(a, b)| a == b)
}

/// Run the full 9-step Nikon Zf C 3.01 firmware repack and verification pipeline.
pub fn repack_package<F>(
    req: &RepackRequest,
    mut on_progress: F,
) -> Result<RepackResult, RepackError>
where
    F: FnMut(ProgressEvent),
{
    const TOTAL: u8 = 9;
    let mut report = |step: u8, title: &str, detail: String| {
        on_progress(ProgressEvent {
            step,
            total_steps: TOTAL,
            title: title.to_string(),
            detail,
        });
    };

    // Fail fast before doing heavy work if output path exists as a file or non-empty dir.
    ensure_safe_output_dir(&req.output_dir)?;

    // -------------------------------------------------------------------------
    // Step 1: Verify stock package size, magic, reversed-32B field, and SHA-256
    // -------------------------------------------------------------------------
    report(
        1,
        "Verify stock package",
        "Reading stock Z_f_0301.bin and checking size, magic (42 06 01 F5), and SHA-256...".into(),
    );
    if !req.stock_package_path.is_file() {
        return Err(RepackError::NotAFile(req.stock_package_path.clone()));
    }
    let stock_meta = fs::metadata(&req.stock_package_path).map_err(|source| RepackError::Io {
        path: req.stock_package_path.clone(),
        source,
    })?;
    if stock_meta.len() as usize != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "stock Z_f_0301.bin",
            expected: PACKAGE_SIZE,
            actual: stock_meta.len() as usize,
        });
    }
    let stock_raw = fs::read(&req.stock_package_path).map_err(|source| RepackError::Io {
        path: req.stock_package_path.clone(),
        source,
    })?;
    if stock_raw.len() != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "stock Z_f_0301.bin",
            expected: PACKAGE_SIZE,
            actual: stock_raw.len(),
        });
    }
    if stock_raw[..4] != PACKAGE_MAGIC {
        return Err(RepackError::InvalidMagic(hex::encode(&stock_raw[..4])));
    }
    if !check_header_reversed_32b(&stock_raw) {
        return Err(RepackError::HeaderReversedFieldMismatch);
    }
    let stock_sha256 = sha256_hex(&stock_raw);
    if stock_sha256 != STOCK_PACKAGE_SHA256 {
        return Err(RepackError::StockPackageShaMismatch {
            expected: STOCK_PACKAGE_SHA256.to_string(),
            actual: stock_sha256,
        });
    }
    report(
        1,
        "Stock package verified",
        format!("Size {PACKAGE_SIZE} B, magic 42 06 01 F5, SHA-256 {stock_sha256} OK."),
    );

    // -------------------------------------------------------------------------
    // Step 2: Load key material, decode stock body, verify SHA-1+K8 & LCG tail
    // -------------------------------------------------------------------------
    report(
        2,
        "Decode stock body",
        format!(
            "Loading runtime key material ({:?}) in memory and decoding stock body...",
            req.key_material.mode()
        ),
    );
    let key = LoadedKeyMaterial::load(&req.key_material)?;
    let (stock_header, mut stock_body) = split_package(stock_raw);
    key.transform_body_in_place(&mut stock_body)?;

    let stock_digest = key.body_digest(&stock_body);
    if stock_digest != stock_header[HEADER_DIGEST_START..HEADER_DIGEST_END] {
        return Err(RepackError::KeyDigestMismatch);
    }
    let expected_stock_tail = lcg_tail(&stock_digest);
    if expected_stock_tail != stock_header[HEADER_TAIL_START..HEADER_TAIL_END] {
        return Err(RepackError::StockLcgTailMismatch);
    }
    let stock_body_sha256 = sha256_hex(&stock_body);
    if stock_body_sha256 != STOCK_BODY_SHA256 {
        return Err(RepackError::StockBodyShaMismatch);
    }
    report(
        2,
        "Stock body decoded",
        format!(
            "SHA-1(body || K8) and LCG tail ({}) match outer header; body SHA-256 {} OK.",
            hex::encode(expected_stock_tail),
            stock_body_sha256
        ),
    );

    // -------------------------------------------------------------------------
    // Step 3: Parse all 5 container components and verify all CRC-16s
    // -------------------------------------------------------------------------
    report(
        3,
        "Verify 5 stock components",
        "Parsing inner directory (ex, _tps, eg, vr, li) and verifying all component + body CRC-16s..."
            .into(),
    );
    let stock_inspection = inspect_body(&stock_body, true)?;
    let names: Vec<&str> = stock_inspection
        .components
        .iter()
        .map(|c| c.name.as_str())
        .collect();
    report(
        3,
        "Stock container verified",
        format!(
            "All 5 components ({}) and whole-body CRC-16/XMODEM PASS.",
            names.join(", ")
        ),
    );

    // -------------------------------------------------------------------------
    // Step 4: Verify stock EG SHA-256 at body offset 0x8E0D4 and label at 0x70
    // -------------------------------------------------------------------------
    report(
        4,
        "Verify stock EG anchor",
        "Checking stock EG SHA-256 at body offset 0x8E0D4 and directory label at 0x70...".into(),
    );
    let stock_eg_comp = stock_inspection
        .components
        .get(2)
        .ok_or_else(|| RepackError::StockEgMismatch("missing component index 2".to_string()))?;
    if stock_eg_comp.name != STOCK_EG_LABEL
        || stock_eg_comp.plaintext_body_offset != EG_BODY_OFFSET
        || stock_eg_comp.bytes_with_crc != EG_SIZE_WITH_CRC
        || stock_eg_comp.sha256_with_crc != STOCK_EG_SHA256
    {
        return Err(RepackError::StockEgMismatch(format!(
            "expected {} at 0x{:X} ({} B, SHA-256 {}), found {} at 0x{:X} ({} B, SHA-256 {})",
            STOCK_EG_LABEL,
            EG_BODY_OFFSET,
            EG_SIZE_WITH_CRC,
            STOCK_EG_SHA256,
            stock_eg_comp.name,
            stock_eg_comp.plaintext_body_offset,
            stock_eg_comp.bytes_with_crc,
            stock_eg_comp.sha256_with_crc
        )));
    }
    if &stock_body[EG_LABEL_OFFSET..EG_LABEL_OFFSET + EG_LABEL_LEN] != STOCK_EG_LABEL.as_bytes() {
        return Err(RepackError::StockEgMismatch(
            "directory label at 0x70 does not match eg2110_030100.bi".to_string(),
        ));
    }
    report(
        4,
        "Stock EG verified",
        format!("Stock EG at 0x{EG_BODY_OFFSET:X} matches pinned SHA-256 {STOCK_EG_SHA256}."),
    );

    // -------------------------------------------------------------------------
    // Step 5: Validate candidate EG size, CRC-16, and 3-site version strings
    // -------------------------------------------------------------------------
    report(
        5,
        "Validate candidate EG",
        "Reading candidate EG, verifying CRC-16/XMODEM, and checking/updating 3 version sites..."
            .into(),
    );
    if !req.candidate_eg_path.is_file() {
        return Err(RepackError::NotAFile(req.candidate_eg_path.clone()));
    }
    let raw_candidate_eg =
        fs::read(&req.candidate_eg_path).map_err(|source| RepackError::Io {
            path: req.candidate_eg_path.clone(),
            source,
        })?;
    let input_eg_sha256 = sha256_hex(&raw_candidate_eg);
    let input_eg_len = raw_candidate_eg.len();
    let (sealed_eg, target_version, eg_before, eg_after, eg_crc_repaired) =
        prepare_candidate_eg(&raw_candidate_eg, &req.version_mode, req.fix_eg_crc)?;
    drop(raw_candidate_eg);
    validate_updatable_c301_version(&target_version)?;
    if !has_functional_eg_modifications(
        &stock_body[EG_BODY_OFFSET..EG_BODY_OFFSET + EG_SIZE_WITH_CRC],
        &sealed_eg,
    ) {
        return Err(RepackError::InvalidCandidateEg(
            "refusing to build unmodded stock firmware with only a version number change".to_string(),
        ));
    }
    let target_label = directory_label_for_version(&target_version)?;
    let output_eg_filename = eg_filename_for_version(&target_version)?;
    let version_changes: Vec<VersionSiteChange> = eg_before
        .version_sites
        .iter()
        .zip(eg_after.version_sites.iter())
        .map(|(b, a)| VersionSiteChange {
            offset_hex: a.offset_hex.clone(),
            va_or_lma: a.va_or_lma.clone(),
            role: a.role.clone(),
            before: b.raw_text.clone(),
            after: a.raw_text.clone(),
        })
        .collect();
    report(
        5,
        "Candidate EG validated",
        format!(
            "Target version {target_version} coherent across all 3 sites; directory label {target_label}; EG CRC-16 PASS{}.",
            if eg_crc_repaired {
                " (repaired bad input EG CRC-16 via --fix-eg-crc)"
            } else {
                ""
            }
        ),
    );

    // -------------------------------------------------------------------------
    // Step 6: Splice EG, update label at 0x70, recompute body CRC-16, re-parse
    // -------------------------------------------------------------------------
    report(
        6,
        "Splice EG & rebuild body",
        format!(
            "Splicing EG into body at 0x{EG_BODY_OFFSET:X}, setting label {target_label}, recomputing body CRC-16..."
        ),
    );
    let mut new_body = stock_body;
    new_body[EG_BODY_OFFSET..EG_BODY_OFFSET + EG_SIZE_WITH_CRC].copy_from_slice(&sealed_eg);
    new_body[EG_LABEL_OFFSET..EG_LABEL_OFFSET + EG_LABEL_LEN]
        .copy_from_slice(target_label.as_bytes());
    let body_crc = crc16_xmodem(&new_body[..BODY_SIZE - 16]);
    new_body[BODY_SIZE - 16..BODY_SIZE - 14].copy_from_slice(&body_crc.to_be_bytes());
    new_body[BODY_SIZE - 14..].fill(0);

    let rebuilt_inspection = inspect_body(&new_body, true)?;
    let rebuilt_eg_comp = &rebuilt_inspection.components[2];
    if rebuilt_eg_comp.name != target_label
        || rebuilt_eg_comp.sha256_with_crc != eg_after.sha256_with_crc
    {
        return Err(RepackError::VerificationFailed(
            "re-parsed EG component does not match candidate EG".to_string(),
        ));
    }
    report(
        6,
        "Rebuilt body verified",
        format!(
            "Re-parsed all 5 components: all component CRC-16s and whole-body CRC-16 PASS (body SHA-256 {}).",
            rebuilt_inspection.sha256
        ),
    );

    // -------------------------------------------------------------------------
    // Step 7: Compute candidate SHA-1(new_body || K8) and LCG tail
    // -------------------------------------------------------------------------
    report(
        7,
        "Compute digest & LCG tail",
        "Computing SHA-1(new_body || K8) and digest-derived 12-byte LCG tail...".into(),
    );
    let new_digest = key.body_digest(&new_body);
    let new_tail = lcg_tail(&new_digest);
    report(
        7,
        "Digest & LCG tail ready",
        format!(
            "Header digest {}, LCG tail {}.",
            hex::encode(new_digest),
            hex::encode(new_tail)
        ),
    );

    // -------------------------------------------------------------------------
    // Step 8: Re-encode body, assemble package, verify round-trip equality
    // -------------------------------------------------------------------------
    report(
        8,
        "Encode & round-trip verify",
        "Encoding body, assembling outer header, and verifying full decode round-trip...".into(),
    );
    let candidate_pkg = seal_package(&key, &stock_header, new_body, &rebuilt_inspection.sha256)?;
    let candidate_pkg_sha256 = sha256_hex(&candidate_pkg);
    let identical_to_stock = candidate_pkg_sha256 == STOCK_PACKAGE_SHA256;
    report(
        8,
        "Round-trip verified",
        format!(
            "Package size {PACKAGE_SIZE} B, round-trip decode/digest/tail PASS; package SHA-256 {}{}",
            candidate_pkg_sha256,
            if identical_to_stock {
                " (byte-for-byte identical to stock Z_f_0301.bin)."
            } else {
                "."
            }
        ),
    );

    // -------------------------------------------------------------------------
    // Step 9: Write outputs safely (no overwrite) and verify disk readback SHA-256
    // -------------------------------------------------------------------------
    report(
        9,
        "Write outputs & verify readback",
        format!(
            "Writing Z_f_0301.bin, {output_eg_filename}, and receipt.json to {}...",
            req.output_dir.display()
        ),
    );
    ensure_safe_output_dir(&req.output_dir)?;
    fs::create_dir_all(&req.output_dir).map_err(|source| RepackError::Io {
        path: req.output_dir.clone(),
        source,
    })?;

    let package_path = req.output_dir.join("Z_f_0301.bin");
    let eg_path = req.output_dir.join(&output_eg_filename);
    let receipt_path = req.output_dir.join("receipt.json");

    write_file_create_new(&package_path, &candidate_pkg)?;
    write_file_create_new(&eg_path, &sealed_eg)?;

    // Independent readback SHA-256 verification from disk.
    let (pkg_read_len, pkg_read_sha) = sha256_file(&package_path)?;
    if pkg_read_len as usize != PACKAGE_SIZE || pkg_read_sha != candidate_pkg_sha256 {
        return Err(RepackError::VerificationFailed(
            "disk readback SHA-256 mismatch for Z_f_0301.bin".to_string(),
        ));
    }
    let (eg_read_len, eg_read_sha) = sha256_file(&eg_path)?;
    if eg_read_len as usize != EG_SIZE_WITH_CRC || eg_read_sha != eg_after.sha256_with_crc {
        return Err(RepackError::VerificationFailed(format!(
            "disk readback SHA-256 mismatch for {output_eg_filename}"
        )));
    }

    let receipt = RepackReceipt {
        schema: RECEIPT_SCHEMA.to_string(),
        target: TARGET_ID.to_string(),
        model: MODEL_NAME.to_string(),
        base_version: BASE_VERSION.to_string(),
        candidate_version: target_version,
        directory_label: target_label,
        status: AUTH_STATUS.to_string(),
        flashable: false,
        identical_to_stock_package: identical_to_stock,
        eg_crc_repaired,
        inputs: ReceiptInputs {
            stock_package: FileBinding {
                name: req
                    .stock_package_path
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .into_owned(),
                bytes: PACKAGE_SIZE,
                sha256: stock_sha256,
            },
            candidate_eg: FileBinding {
                name: req
                    .candidate_eg_path
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .into_owned(),
                bytes: input_eg_len,
                sha256: input_eg_sha256,
            },
            candidate_eg_input_had_crc: eg_before.has_crc,
            key_material: SensitiveInputBinding {
                mode: key.mode(),
                present: true,
                sensitive: true,
                local_only: true,
            },
            vendor_rsa_signing_material: false,
        },
        outputs: ReceiptOutputs {
            package: OutputFileBinding {
                name: "Z_f_0301.bin".to_string(),
                bytes: PACKAGE_SIZE,
                sha256: candidate_pkg_sha256.clone(),
                readback_sha256_verified: true,
            },
            eg: OutputFileBinding {
                name: output_eg_filename.clone(),
                bytes: EG_SIZE_WITH_CRC,
                sha256: eg_after.sha256_with_crc.clone(),
                readback_sha256_verified: true,
            },
            plaintext_body_sha256: rebuilt_inspection.sha256.clone(),
            header_sha1_digest_hex: hex::encode(new_digest),
            header_lcg_tail_hex: hex::encode(new_tail),
        },
        version_sites: version_changes,
        components: rebuilt_inspection.components,
        checks: RepackChecks {
            stock_package_size_magic_sha256: true,
            header_reversed_32b: true,
            stock_k8_digest: true,
            stock_lcg_tail: true,
            stock_body_sha256: true,
            stock_components_and_body_crc16: true,
            stock_eg_sha256: true,
            candidate_eg_crc16: true,
            version_sites_coherent: true,
            rebuilt_components_and_body_crc16: true,
            candidate_roundtrip_digest_and_tail: true,
            disk_readback_sha256: true,
            outer_authentication_applied: false,
        },
        safety_notices: vec![
            "PACKAGED_INTERNAL_INTEGRITY_ONLY: All 5 component CRC-16s, whole-body CRC-16, SHA-1+K8 digest, LCG tail, XOR/CTR round-trip, and disk readback SHA-256 passed, but vendor outer RSA signing is NOT applied.".to_string(),
            "Local packaging verification does NOT establish camera admission or flash safety. Keep a verified sappOS-zf 128 MiB NOR backup before touching camera flash.".to_string(),
            "Disconnect any USB cable before opening the Nikon Zf firmware update menu (USB disables the update menu on EXPEED 7 bodies).".to_string(),
            crate::sd::SIDECAR_NOTICE.to_string(),
        ],
    };

    let mut receipt_json = serde_json::to_string_pretty(&receipt).map_err(|e| {
        RepackError::VerificationFailed(format!("failed to serialize receipt JSON: {e}"))
    })?;
    receipt_json.push('\n');
    write_file_create_new(&receipt_path, receipt_json.as_bytes())?;

    report(
        9,
        "Complete (PACKAGED_INTERNAL_INTEGRITY_ONLY)",
        format!(
            "Readback SHA-256 verified! Wrote Z_f_0301.bin ({candidate_pkg_sha256}), {output_eg_filename}, and receipt.json."
        ),
    );

    Ok(RepackResult {
        output_dir: req.output_dir.clone(),
        package_path,
        eg_path,
        receipt_path,
        receipt,
    })
}
