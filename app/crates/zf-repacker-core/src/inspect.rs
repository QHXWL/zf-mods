use std::fs::{self, File};
use std::io::{Read, Seek, SeekFrom};
use std::path::Path;

use serde::{Deserialize, Serialize};

use crate::constants::{
    BODY_OFFSET, BODY_SIZE, EG_BODY_OFFSET, EG_PAYLOAD_SIZE, EG_SIZE_WITH_CRC, HEADER_DIGEST_END,
    HEADER_DIGEST_START, HEADER_TAIL_END, HEADER_TAIL_START, K8_SIZE, PACKAGE_MAGIC, PACKAGE_SIZE,
    STOCK_PACKAGE_SHA256, VERSION_PREFIX, VERSION_RECORD_LEN, VERSION_SITES,
};
use crate::container::{inspect_body, BodyInspection};
use crate::crypto::{
    lcg_tail, probe_key_json, sha256_hex, KeyMaterialInput, LoadedKeyMaterial,
};
use crate::eg::{
    coherent_version_from_sites, inspect_eg_bytes, validate_version_str, EgInspection,
    VersionSiteReading,
};
use crate::error::RepackError;
use crate::repack::check_header_reversed_32b;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackageHeaderInspection {
    pub file_size: usize,
    pub expected_size_ok: bool,
    pub magic_hex: String,
    pub magic_ok: bool,
    pub sha256: String,
    pub is_stock_c301: bool,
    pub header_reversed_32b_ok: bool,
    pub header_digest_hex: String,
    pub stored_lcg_tail_hex: String,
    pub computed_lcg_tail_hex: String,
    pub lcg_tail_ok: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DecryptedPackageInspection {
    pub k8_digest_ok: bool,
    pub computed_digest_hex: String,
    pub body: BodyInspection,
    pub eg: Option<EgInspection>,
}

#[allow(clippy::large_enum_variant)]
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum InspectReport {
    Package {
        file_name: String,
        header: PackageHeaderInspection,
        decrypted: Option<DecryptedPackageInspection>,
        decrypt_error: Option<String>,
    },
    Eg {
        file_name: String,
        eg: EgInspection,
    },
}

/// Inspect a Nikon Zf `.bin` package or `.eg.bin`/`.bi` firmware image.
/// If `key` is supplied for a package, decrypts in memory and verifies SHA-1+K8,
/// all 5 component CRCs, whole-body CRC-16, and inner EG 3-site versions.
pub fn inspect_path(
    path: &Path,
    key: Option<&KeyMaterialInput>,
) -> Result<InspectReport, RepackError> {
    if !path.is_file() {
        return Err(RepackError::NotAFile(path.to_path_buf()));
    }
    let meta = fs::metadata(path).map_err(|source| RepackError::Io {
        path: path.to_path_buf(),
        source,
    })?;
    let size = meta.len();
    let file_name = path
        .file_name()
        .unwrap_or_default()
        .to_string_lossy()
        .into_owned();

    // Check if EG size first.
    if size as usize == EG_SIZE_WITH_CRC || size as usize == EG_PAYLOAD_SIZE {
        let data = fs::read(path).map_err(|source| RepackError::Io {
            path: path.to_path_buf(),
            source,
        })?;
        let eg = inspect_eg_bytes(&data)?;
        return Ok(InspectReport::Eg { file_name, eg });
    }

    // Check if package (exact Zf C3.01 size or starts with new-scheme magic 42 06 01 F5 and >= 0x260).
    let mut head = [0u8; 4];
    if size >= BODY_OFFSET as u64 {
        let mut f = File::open(path).map_err(|source| RepackError::Io {
            path: path.to_path_buf(),
            source,
        })?;
        f.read_exact(&mut head).map_err(|source| RepackError::Io {
            path: path.to_path_buf(),
            source,
        })?;
    }

    if size as usize == PACKAGE_SIZE || (size >= BODY_OFFSET as u64 && head == PACKAGE_MAGIC) {
        let raw = fs::read(path).map_err(|source| RepackError::Io {
            path: path.to_path_buf(),
            source,
        })?;
        let magic_ok = raw.len() >= 4 && raw[..4] == PACKAGE_MAGIC;
        let sha256 = sha256_hex(&raw);
        let is_stock_c301 = raw.len() == PACKAGE_SIZE && sha256 == STOCK_PACKAGE_SHA256;
        let header_reversed_32b_ok = check_header_reversed_32b(&raw);

        let mut header_digest = [0u8; 20];
        header_digest.copy_from_slice(&raw[HEADER_DIGEST_START..HEADER_DIGEST_END]);
        let stored_tail = &raw[HEADER_TAIL_START..HEADER_TAIL_END];
        let computed_tail = lcg_tail(&header_digest);
        let lcg_tail_ok = stored_tail == computed_tail;

        let header = PackageHeaderInspection {
            file_size: raw.len(),
            expected_size_ok: raw.len() == PACKAGE_SIZE,
            magic_hex: hex::encode(&raw[..4]),
            magic_ok,
            sha256,
            is_stock_c301,
            header_reversed_32b_ok,
            header_digest_hex: hex::encode(header_digest),
            stored_lcg_tail_hex: hex::encode(stored_tail),
            computed_lcg_tail_hex: hex::encode(computed_tail),
            lcg_tail_ok,
        };

        let (decrypted, decrypt_error) = if let Some(key_input) = key {
            if raw.len() != PACKAGE_SIZE {
                (
                    None,
                    Some(format!(
                        "Cannot decrypt: package size is {} B (expected Zf C 3.01 size {} B)",
                        raw.len(),
                        PACKAGE_SIZE
                    )),
                )
            } else {
                match LoadedKeyMaterial::load(key_input) {
                    Ok(loaded) => {
                        let mut body = raw[BODY_OFFSET..].to_vec();
                        match loaded.transform_body_in_place(&mut body) {
                            Ok(()) => {
                                let computed_digest = loaded.body_digest(&body);
                                let k8_digest_ok = computed_digest == header_digest;
                                match inspect_body(&body, false) {
                                    Ok(body_info) => {
                                        let eg_info = if body.len()
                                            >= EG_BODY_OFFSET + EG_SIZE_WITH_CRC
                                        {
                                            inspect_eg_bytes(
                                                &body[EG_BODY_OFFSET
                                                    ..EG_BODY_OFFSET + EG_SIZE_WITH_CRC],
                                            )
                                            .ok()
                                        } else {
                                            None
                                        };
                                        (
                                            Some(DecryptedPackageInspection {
                                                k8_digest_ok,
                                                computed_digest_hex: hex::encode(computed_digest),
                                                body: body_info,
                                                eg: eg_info,
                                            }),
                                            None,
                                        )
                                    }
                                    Err(e) => (
                                        None,
                                        Some(format!(
                                            "Decryption succeeded but container parse failed (wrong key material?): {e}"
                                        )),
                                    ),
                                }
                            }
                            Err(e) => (None, Some(e.to_string())),
                        }
                    }
                    Err(e) => (None, Some(e.to_string())),
                }
            }
        } else {
            (None, None)
        };

        return Ok(InspectReport::Package {
            file_name,
            header,
            decrypted,
            decrypt_error,
        });
    }

    Err(RepackError::UnsupportedInspectFile {
        path: path.to_path_buf(),
        actual: size,
    })
}

/// Lightweight inline status badge for GUI file fields (reads only metadata + tiny offsets).
#[derive(Debug, Clone)]
pub struct QuickProbe {
    pub ok: bool,
    pub summary: String,
    pub detected_version: Option<String>,
}

pub fn quick_probe_stock_file(path: &Path) -> QuickProbe {
    if !path.is_file() {
        return QuickProbe {
            ok: false,
            summary: "File not found".into(),
            detected_version: None,
        };
    }
    let meta = match fs::metadata(path) {
        Ok(m) => m,
        Err(e) => {
            return QuickProbe {
                ok: false,
                summary: format!("Unreadable: {e}"),
                detected_version: None,
            }
        }
    };
    let size = meta.len() as usize;
    if size != PACKAGE_SIZE {
        return QuickProbe {
            ok: false,
            summary: format!("Wrong size: {size} B (expected {PACKAGE_SIZE} B)"),
            detected_version: None,
        };
    }
    let mut header = [0u8; BODY_OFFSET];
    let read_ok = File::open(path).and_then(|mut f| f.read_exact(&mut header));
    if let Err(e) = read_ok {
        return QuickProbe {
            ok: false,
            summary: format!("Read error: {e}"),
            detected_version: None,
        };
    }
    if header[..4] != PACKAGE_MAGIC {
        return QuickProbe {
            ok: false,
            summary: format!(
                "Bad magic: {} (expected 420601f5)",
                hex::encode(&header[..4])
            ),
            detected_version: None,
        };
    }
    let rev_ok = check_header_reversed_32b(&header);
    let mut digest = [0u8; 20];
    digest.copy_from_slice(&header[HEADER_DIGEST_START..HEADER_DIGEST_END]);
    let tail_ok = lcg_tail(&digest) == header[HEADER_TAIL_START..HEADER_TAIL_END];
    if rev_ok && tail_ok {
        QuickProbe {
            ok: true,
            summary: "107,820,261 B | Magic 420601F5 | Header LCG OK (SHA-256 verified on repack)"
                .into(),
            detected_version: None,
        }
    } else {
        QuickProbe {
            ok: false,
            summary: format!("Header integrity check failed (rev32={rev_ok}, lcg_tail={tail_ok})"),
            detected_version: None,
        }
    }
}

pub fn quick_probe_eg_file(path: &Path) -> QuickProbe {
    if !path.is_file() {
        return QuickProbe {
            ok: false,
            summary: "File not found".into(),
            detected_version: None,
        };
    }
    let meta = match fs::metadata(path) {
        Ok(m) => m,
        Err(e) => {
            return QuickProbe {
                ok: false,
                summary: format!("Unreadable: {e}"),
                detected_version: None,
            }
        }
    };
    let size = meta.len() as usize;
    let crc_note = match size {
        EG_SIZE_WITH_CRC => "with CRC-16",
        EG_PAYLOAD_SIZE => "payload only (CRC will be computed)",
        other => {
            return QuickProbe {
                ok: false,
                summary: format!(
                    "Wrong size: {other} B (expected {EG_SIZE_WITH_CRC} or {EG_PAYLOAD_SIZE} B)"
                ),
                detected_version: None,
            }
        }
    };

    let mut f = match File::open(path) {
        Ok(f) => f,
        Err(e) => {
            return QuickProbe {
                ok: false,
                summary: format!("Open error: {e}"),
                detected_version: None,
            }
        }
    };

    let mut sites = Vec::with_capacity(3);
    for spec in VERSION_SITES {
        let mut buf = [0u8; VERSION_RECORD_LEN];
        if f.seek(SeekFrom::Start(spec.offset as u64)).is_err() || f.read_exact(&mut buf).is_err() {
            return QuickProbe {
                ok: false,
                summary: "Failed to read EG version sites".into(),
                detected_version: None,
            };
        }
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

    if let Some(ver) = coherent_version_from_sites(&sites) {
        QuickProbe {
            ok: true,
            summary: format!("{size} B ({crc_note}) | Coherent version Ver.{ver}"),
            detected_version: Some(ver),
        }
    } else {
        let vals: Vec<&str> = sites.iter().map(|s| s.raw_text.as_str()).collect();
        QuickProbe {
            ok: false,
            summary: format!(
                "{size} B ({crc_note}) | Incoherent version sites: {}",
                vals.join(" / ")
            ),
            detected_version: None,
        }
    }
}

pub fn quick_probe_stream_file(path: &Path) -> QuickProbe {
    if !path.is_file() {
        return QuickProbe {
            ok: false,
            summary: "File not found".into(),
            detected_version: None,
        };
    }
    match fs::metadata(path) {
        Ok(m) if m.len() as usize == BODY_SIZE => QuickProbe {
            ok: true,
            summary: "107,819,653 B XOR stream (local only; never logged)".into(),
            detected_version: None,
        },
        Ok(m) => QuickProbe {
            ok: false,
            summary: format!("Wrong size: {} B (expected {BODY_SIZE} B)", m.len()),
            detected_version: None,
        },
        Err(e) => QuickProbe {
            ok: false,
            summary: format!("Unreadable: {e}"),
            detected_version: None,
        },
    }
}

pub fn quick_probe_k8_file(path: &Path) -> QuickProbe {
    if !path.is_file() {
        return QuickProbe {
            ok: false,
            summary: "File not found".into(),
            detected_version: None,
        };
    }
    match fs::metadata(path) {
        Ok(m) if m.len() as usize == K8_SIZE => QuickProbe {
            ok: true,
            summary: "8 B K8 digest suffix (local only; never logged)".into(),
            detected_version: None,
        },
        Ok(m) => QuickProbe {
            ok: false,
            summary: format!("Wrong size: {} B (expected {K8_SIZE} B)", m.len()),
            detected_version: None,
        },
        Err(e) => QuickProbe {
            ok: false,
            summary: format!("Unreadable: {e}"),
            detected_version: None,
        },
    }
}

pub fn quick_probe_key_json_file(path: &Path) -> QuickProbe {
    match probe_key_json(path) {
        Ok(p) if p.valid => QuickProbe {
            ok: true,
            summary: "Valid JSON schema (AES-256 32 B + CTR IV 16 B + K8 8 B; in-memory only)"
                .into(),
            detected_version: None,
        },
        Ok(_) => QuickProbe {
            ok: false,
            summary: "Invalid key JSON".into(),
            detected_version: None,
        },
        Err(e) => QuickProbe {
            ok: false,
            summary: e.to_string(),
            detected_version: None,
        },
    }
}
