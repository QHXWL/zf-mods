use std::collections::HashSet;

use serde::{Deserialize, Serialize};

use crate::constants::BODY_OFFSET;
use crate::crypto::{crc16_xmodem, sha256_hex, sha256_with_and_without_crc};
use crate::error::RepackError;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ComponentInfo {
    pub index: usize,
    pub name: String,
    pub plaintext_body_offset: usize,
    pub encrypted_package_offset: usize,
    pub bytes_with_crc: usize,
    pub payload_bytes: usize,
    pub crc16_residue: u16,
    pub crc16_ok: bool,
    pub sha256_with_crc: String,
    pub payload_sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BodyInspection {
    pub bytes: usize,
    pub sha256: String,
    pub header_bytes: usize,
    pub component_count: usize,
    pub components: Vec<ComponentInfo>,
    pub whole_body_crc16_residue: u16,
    pub whole_body_crc16_ok: bool,
    pub trailing_zeros_ok: bool,
}

fn read_u32_be(data: &[u8], offset: usize) -> u32 {
    u32::from_be_bytes([
        data[offset],
        data[offset + 1],
        data[offset + 2],
        data[offset + 3],
    ])
}

fn validate_component_name(name: &[u8], seen: &mut HashSet<String>) -> Result<String, RepackError> {
    if name.is_empty() || name.len() > 16 || name == b"." || name == b".." {
        return Err(RepackError::InvalidContainer(
            "empty, overlong, or relative component name".to_string(),
        ));
    }
    if !name
        .iter()
        .all(|&b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'.' | b'-'))
    {
        return Err(RepackError::InvalidContainer(
            "component name contains disallowed characters".to_string(),
        ));
    }
    let s = std::str::from_utf8(name)
        .map_err(|_| RepackError::InvalidContainer("non-UTF8 component name".to_string()))?
        .to_string();
    let lower = s.to_ascii_lowercase();
    if !seen.insert(lower) {
        return Err(RepackError::InvalidContainer(format!(
            "duplicate component name '{s}'"
        )));
    }
    Ok(s)
}

/// Parse and validate the 5-component Nikon Zf plaintext container directory and CRCs.
///
/// Matches `zf_c301.py::inspect_body`:
/// - `body[0..32] == b" " * 32`
/// - `count == 5`, `header == 208`, `reserved0 == 0`, `reserved1 == 0`
/// - 5 directory rows at `48 + 32 * i`: `>16s4I` (`label`, `offset`, `size`, `r0`, `r1`)
/// - Each component is contiguous starting at `offset = 208` and ends at `body.len() - 16`
/// - Whole-body CRC-16 at `-16..-14`, followed by 14 zero bytes at `-14..`
pub fn inspect_body(body: &[u8], require_crcs: bool) -> Result<BodyInspection, RepackError> {
    if body.len() < 224 || !body[..32].iter().all(|&b| b == b' ') {
        return Err(RepackError::InvalidContainer(
            "invalid Zf plaintext prefix (expected 32 ASCII spaces) or length < 224".to_string(),
        ));
    }
    let count = read_u32_be(body, 32) as usize;
    let header = read_u32_be(body, 36) as usize;
    let reserved0 = read_u32_be(body, 40);
    let reserved1 = read_u32_be(body, 44);
    if count != 5 || header != 208 || reserved0 != 0 || reserved1 != 0 {
        return Err(RepackError::InvalidContainer(format!(
            "invalid Zf directory geometry (count={count}, header={header}, r0={reserved0}, r1={reserved1})"
        )));
    }

    let mut previous = header;
    let mut seen = HashSet::new();
    let mut components = Vec::with_capacity(count);

    for i in 0..count {
        let row_off = 48 + 32 * i;
        let label = &body[row_off..row_off + 16];
        let offset = read_u32_be(body, row_off + 16) as usize;
        let size = read_u32_be(body, row_off + 20) as usize;
        let r0 = read_u32_be(body, row_off + 24);
        let r1 = read_u32_be(body, row_off + 28);

        let trimmed_len = label
            .iter()
            .rposition(|&b| b != 0)
            .map(|p| p + 1)
            .unwrap_or(0);
        let name_bytes = &label[..trimmed_len];
        // Verify zero padding after name (no embedded NULs followed by garbage).
        if name_bytes.contains(&0) {
            return Err(RepackError::InvalidContainer(format!(
                "component row {i} label has non-zero bytes after NUL terminator"
            )));
        }
        let name = validate_component_name(name_bytes, &mut seen)?;

        if r0 != 0 || r1 != 0 || offset != previous || size < 2 || offset + size > body.len() - 16 {
            return Err(RepackError::InvalidContainer(format!(
                "invalid bounds or reserved fields for component '{name}' (offset=0x{offset:X}, expected=0x{previous:X}, size={size})"
            )));
        }

        let content = &body[offset..offset + size];
        let residue = crc16_xmodem(content);
        let crc_ok = residue == 0;
        if require_crcs && !crc_ok {
            return Err(RepackError::ComponentCrcFailed { name, residue });
        }

        let (payload, crc) = content.split_at(size - 2);
        let (sha256_with_crc, payload_sha256) = sha256_with_and_without_crc(payload, crc);
        components.push(ComponentInfo {
            index: i,
            name,
            plaintext_body_offset: offset,
            encrypted_package_offset: BODY_OFFSET + offset,
            bytes_with_crc: size,
            payload_bytes: size - 2,
            crc16_residue: residue,
            crc16_ok: crc_ok,
            sha256_with_crc,
            payload_sha256,
        });

        previous = offset + size;
    }

    if previous != body.len() - 16 {
        return Err(RepackError::InvalidContainer(format!(
            "component extent ends at 0x{previous:X}, expected 0x{:X}",
            body.len() - 16
        )));
    }

    let trailing_zeros_ok = body[body.len() - 14..].iter().all(|&b| b == 0);
    if !trailing_zeros_ok {
        return Err(RepackError::InvalidContainer(
            "trailing 14 trailer bytes are not all zero".to_string(),
        ));
    }

    let whole_body_crc16_residue = crc16_xmodem(&body[..body.len() - 14]);
    let whole_body_crc16_ok = whole_body_crc16_residue == 0;
    if require_crcs && !whole_body_crc16_ok {
        return Err(RepackError::BodyCrcFailed {
            residue: whole_body_crc16_residue,
        });
    }

    Ok(BodyInspection {
        bytes: body.len(),
        sha256: sha256_hex(body),
        header_bytes: header,
        component_count: count,
        components,
        whole_body_crc16_residue,
        whole_body_crc16_ok,
        trailing_zeros_ok,
    })
}
