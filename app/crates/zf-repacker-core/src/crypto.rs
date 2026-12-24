use std::fmt;
use std::fs::File;
use std::io::{BufReader, Read};
use std::ops::Range;
use std::path::{Path, PathBuf};

use aes::Aes256;
use ctr::cipher::{KeyIvInit, StreamCipher};
use serde::{Deserialize, Serialize};
use sha1::{Digest, Sha1};
use sha2::Sha256;

use crate::constants::{
    AES_KEY_SIZE, BODY_OFFSET, BODY_SIZE, CTR_IV_SIZE, EG_BODY_OFFSET, EG_SIZE_WITH_CRC,
    HEADER_DIGEST_END, HEADER_DIGEST_START, HEADER_TAIL_END, HEADER_TAIL_START, K8_SIZE,
    PACKAGE_MAGIC, PACKAGE_SIZE, STOCK_BODY_SHA256, STOCK_EG_SHA256, STOCK_PACKAGE_SHA256,
};
use crate::container::inspect_body;
use crate::error::RepackError;
use crate::repack::check_header_reversed_32b;

type Aes256Ctr = ctr::Ctr128BE<Aes256>;

/// Precomputed CRC-16/CCITT-XMODEM lookup tables (poly 0x1021, init 0x0000, MSB-first).
/// Matches Python `binascii.crc_hqx(data, 0)`. Table `n` is for a byte with `n` more after it.
static CRC16_XMODEM_TABLES: [[u16; 256]; 8] = {
    let mut tables = [[0u16; 256]; 8];
    let mut i = 0usize;
    while i < 256 {
        let mut crc = (i as u16) << 8;
        let mut bit = 0;
        while bit < 8 {
            if (crc & 0x8000) != 0 {
                crc = (crc << 1) ^ 0x1021;
            } else {
                crc <<= 1;
            }
            bit += 1;
        }
        tables[0][i] = crc;
        i += 1;
    }
    let mut n = 256;
    while n < 8 * 256 {
        let crc = tables[n / 256 - 1][n % 256];
        tables[n / 256][n % 256] = (crc << 8) ^ tables[0][(crc >> 8) as usize];
        n += 1;
    }
    tables
};

/// Incremental CRC-16/CCITT-XMODEM update, eight bytes at a time.
pub fn crc16_xmodem_update(mut crc: u16, data: &[u8]) -> u16 {
    let t = &CRC16_XMODEM_TABLES;
    let (blocks, rest) = data.as_chunks::<8>();
    for b in blocks {
        let [high, low] = crc.to_be_bytes();
        crc = t[7][usize::from(b[0] ^ high)]
            ^ t[6][usize::from(b[1] ^ low)]
            ^ t[5][usize::from(b[2])]
            ^ t[4][usize::from(b[3])]
            ^ t[3][usize::from(b[4])]
            ^ t[2][usize::from(b[5])]
            ^ t[1][usize::from(b[6])]
            ^ t[0][usize::from(b[7])];
    }
    for &b in rest {
        crc = (crc << 8) ^ t[0][usize::from((crc >> 8) as u8 ^ b)];
    }
    crc
}

/// Compute CRC-16/CCITT-XMODEM matching Python `binascii.crc_hqx(data, 0)`.
#[inline]
pub fn crc16_xmodem(data: &[u8]) -> u16 {
    crc16_xmodem_update(0, data)
}

/// Compute lowercase hex SHA-256 of an in-memory buffer.
pub fn sha256_hex(data: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(data);
    hex::encode(hasher.finalize())
}

/// SHA-256 of `payload` followed by its CRC, and of `payload` alone, in one pass.
pub(crate) fn sha256_with_and_without_crc(payload: &[u8], crc: &[u8]) -> (String, String) {
    let alone = Sha256::new_with_prefix(payload);
    let sealed = alone.clone().chain_update(crc);
    (hex::encode(sealed.finalize()), hex::encode(alone.finalize()))
}

/// Compute file byte size and lowercase hex SHA-256 by streaming in 1 MiB chunks.
pub fn sha256_file(path: &Path) -> Result<(u64, String), RepackError> {
    sha256_file_with_progress(path, |_| {})
}

/// Size and SHA-256 of a file, and the SHA-256 of each of these parts of it, all from one read.
pub fn sha256_file_and_parts(path: &Path, parts: &[Range<u64>]) -> Result<(u64, String, Vec<String>), RepackError> {
    let mut hashers = vec![Sha256::new(); parts.len()];
    let (size, all) = sha256_file_with(path, |chunk, end| {
        let start = end - chunk.len() as u64;
        for (part, hasher) in parts.iter().zip(&mut hashers) {
            let (from, to) = (part.start.clamp(start, end), part.end.clamp(start, end));
            hasher.update(&chunk[(from - start) as usize..(to.max(from) - start) as usize]);
        }
    })?;
    Ok((size, all, hashers.into_iter().map(|h| hex::encode(h.finalize())).collect()))
}

pub(crate) fn sha256_file_with_progress(
    path: &Path,
    mut progress: impl FnMut(u64),
) -> Result<(u64, String), RepackError> {
    sha256_file_with(path, |_, total| progress(total))
}

/// `each` gets every chunk and the number of bytes read so far.
fn sha256_file_with(path: &Path, mut each: impl FnMut(&[u8], u64)) -> Result<(u64, String), RepackError> {
    let file = File::open(path).map_err(|source| RepackError::Io {
        path: path.to_path_buf(),
        source,
    })?;
    let mut reader = BufReader::with_capacity(1024 * 1024, file);
    let mut hasher = Sha256::new();
    let mut buf = vec![0u8; 1024 * 1024];
    let mut total = 0u64;
    loop {
        let n = reader.read(&mut buf).map_err(|source| RepackError::Io {
            path: path.to_path_buf(),
            source,
        })?;
        if n == 0 {
            break;
        }
        hasher.update(&buf[..n]);
        total += n as u64;
        each(&buf[..n], total);
    }
    Ok((total, hex::encode(hasher.finalize())))
}

/// Compute Nikon Zf outer header digest: `SHA1(plaintext_body || K8)`.
pub(crate) fn sha1_body_with_k8(body: &[u8], k8: &[u8; K8_SIZE]) -> [u8; 20] {
    let mut hasher = Sha1::new();
    hasher.update(body);
    hasher.update(k8);
    let out = hasher.finalize();
    let mut digest = [0u8; 20];
    digest.copy_from_slice(&out);
    digest
}

/// Compute the 12-byte digest-derived LCG tail stored at header `0x254..0x260`.
///
/// Starts from `state = digest[0]`, runs 32 iterations of
/// `state = (214013 * state + 2531011) & 0xFFFFFFFF`,
/// and emits `(state >> 16) & 0xFF` for iterations 20..=31.
pub fn lcg_tail(digest: &[u8; 20]) -> [u8; 12] {
    let mut state: u32 = digest[0] as u32;
    let mut out = [0u8; 12];
    for index in 0..32u32 {
        state = state.wrapping_mul(214_013).wrapping_add(2_531_011);
        if index >= 20 {
            out[(index - 20) as usize] = ((state >> 16) & 0xFF) as u8;
        }
    }
    out
}

/// In-memory hex key string that redacts Debug output and zeroizes its buffer on drop.
#[derive(Clone, PartialEq, Eq)]
pub struct InlineKeyHex(String);

impl InlineKeyHex {
    pub fn new(value: impl Into<String>) -> Self {
        Self(value.into())
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl fmt::Debug for InlineKeyHex {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("\"<redacted>\"")
    }
}

impl Drop for InlineKeyHex {
    fn drop(&mut self) {
        // SAFETY: zeroing UTF-8 bytes to 0x00 leaves valid UTF-8 (all NULs) before deallocation.
        unsafe {
            zeroize_slice(self.0.as_bytes_mut());
        }
    }
}

/// Check whether `s` (after trimming whitespace) contains exact `expected_bytes * 2` hex characters.
pub fn is_valid_hex_len(s: &str, expected_bytes: usize) -> bool {
    let trimmed = s.trim();
    trimmed.len() == expected_bytes * 2 && trimmed.bytes().all(|b| b.is_ascii_hexdigit())
}

/// User-supplied runtime key material source (file paths or in-memory hex; never persisted).
#[derive(Clone, PartialEq, Eq)]
pub enum KeyMaterialInput {
    StreamAndK8 {
        stream_path: PathBuf,
        k8_path: PathBuf,
    },
    KeyJson {
        json_path: PathBuf,
    },
    InlineAes256Ctr {
        aes_key_hex: InlineKeyHex,
        ctr_iv_hex: InlineKeyHex,
        digest_suffix_hex: InlineKeyHex,
    },
}

impl fmt::Debug for KeyMaterialInput {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            KeyMaterialInput::StreamAndK8 {
                stream_path,
                k8_path,
            } => f
                .debug_struct("KeyMaterialInput::StreamAndK8")
                .field("stream_path", stream_path)
                .field("k8_path", k8_path)
                .finish(),
            KeyMaterialInput::KeyJson { json_path } => f
                .debug_struct("KeyMaterialInput::KeyJson")
                .field("json_path", json_path)
                .finish(),
            KeyMaterialInput::InlineAes256Ctr { .. } => f
                .debug_struct("KeyMaterialInput::InlineAes256Ctr")
                .field("aes_key_hex", &"<redacted>")
                .field("ctr_iv_hex", &"<redacted>")
                .field("digest_suffix_hex", &"<redacted>")
                .finish(),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum KeyMaterialMode {
    StreamAndK8,
    KeyJson,
}

impl KeyMaterialInput {
    pub fn mode(&self) -> KeyMaterialMode {
        match self {
            KeyMaterialInput::StreamAndK8 { .. } => KeyMaterialMode::StreamAndK8,
            KeyMaterialInput::KeyJson { .. } | KeyMaterialInput::InlineAes256Ctr { .. } => {
                KeyMaterialMode::KeyJson
            }
        }
    }
}

/// Zero a byte slice using volatile writes so the compiler cannot elide scrubbing.
fn zeroize_slice(buf: &mut [u8]) {
    for b in buf.iter_mut() {
        // SAFETY: `b` is a valid, aligned mutable reference to a `u8`.
        unsafe {
            std::ptr::write_volatile(b, 0);
        }
    }
    std::sync::atomic::compiler_fence(std::sync::atomic::Ordering::SeqCst);
}

#[derive(Deserialize)]
struct KeyJsonSchema {
    aes_key: String,
    ctr_iv: String,
    digest_suffix: String,
}

/// Secret key material kept strictly in memory and wiped on drop.
/// Never implements Serialize or exposes raw key bytes in Debug/Display.
pub enum LoadedKeyMaterial {
    StreamAndK8 {
        stream: Vec<u8>,
        k8: [u8; K8_SIZE],
    },
    Aes256Ctr {
        aes_key: [u8; AES_KEY_SIZE],
        ctr_iv: [u8; CTR_IV_SIZE],
        k8: [u8; K8_SIZE],
    },
}

impl fmt::Debug for LoadedKeyMaterial {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            LoadedKeyMaterial::StreamAndK8 { stream, .. } => f
                .debug_struct("LoadedKeyMaterial::StreamAndK8")
                .field("stream_bytes", &stream.len())
                .field("k8_bytes", &K8_SIZE)
                .field("secret_material", &"<redacted>")
                .finish(),
            LoadedKeyMaterial::Aes256Ctr { .. } => f
                .debug_struct("LoadedKeyMaterial::Aes256Ctr")
                .field("aes_key_bytes", &AES_KEY_SIZE)
                .field("ctr_iv_bytes", &CTR_IV_SIZE)
                .field("k8_bytes", &K8_SIZE)
                .field("secret_material", &"<redacted>")
                .finish(),
        }
    }
}

impl Drop for LoadedKeyMaterial {
    fn drop(&mut self) {
        match self {
            LoadedKeyMaterial::StreamAndK8 { stream, k8 } => {
                zeroize_slice(stream);
                zeroize_slice(k8);
            }
            LoadedKeyMaterial::Aes256Ctr {
                aes_key,
                ctr_iv,
                k8,
            } => {
                zeroize_slice(aes_key);
                zeroize_slice(ctr_iv);
                zeroize_slice(k8);
            }
        }
    }
}

fn decode_exact_hex<const N: usize>(field_name: &'static str, s: &str) -> Result<[u8; N], RepackError> {
    let trimmed = s.trim();
    if trimmed.len() != N * 2 {
        return Err(RepackError::InvalidKeyJson(format!(
            "field '{field_name}' must be exactly {} hex characters ({N} bytes)",
            N * 2
        )));
    }
    let mut raw = hex::decode(trimmed).map_err(|_| {
        RepackError::InvalidKeyJson(format!("field '{field_name}' contains invalid hex characters"))
    })?;
    let mut out = [0u8; N];
    out.copy_from_slice(&raw);
    zeroize_slice(&mut raw);
    Ok(out)
}

impl LoadedKeyMaterial {
    pub fn load(input: &KeyMaterialInput) -> Result<Self, RepackError> {
        match input {
            KeyMaterialInput::StreamAndK8 {
                stream_path,
                k8_path,
            } => {
                if !stream_path.is_file() {
                    return Err(RepackError::NotAFile(stream_path.clone()));
                }
                if !k8_path.is_file() {
                    return Err(RepackError::NotAFile(k8_path.clone()));
                }
                let k8_vec = std::fs::read(k8_path).map_err(|source| RepackError::Io {
                    path: k8_path.clone(),
                    source,
                })?;
                if k8_vec.len() != K8_SIZE {
                    let mut tmp = k8_vec;
                    let actual = tmp.len();
                    zeroize_slice(&mut tmp);
                    return Err(RepackError::InvalidSize {
                        label: "K8 digest suffix",
                        expected: K8_SIZE,
                        actual,
                    });
                }
                let mut k8 = [0u8; K8_SIZE];
                k8.copy_from_slice(&k8_vec);
                let mut tmp = k8_vec;
                zeroize_slice(&mut tmp);

                let stream_meta = std::fs::metadata(stream_path).map_err(|source| RepackError::Io {
                    path: stream_path.clone(),
                    source,
                })?;
                if stream_meta.len() as usize != BODY_SIZE {
                    zeroize_slice(&mut k8);
                    return Err(RepackError::InvalidSize {
                        label: "XOR body stream",
                        expected: BODY_SIZE,
                        actual: stream_meta.len() as usize,
                    });
                }
                let stream = std::fs::read(stream_path).map_err(|source| {
                    zeroize_slice(&mut k8);
                    RepackError::Io {
                        path: stream_path.clone(),
                        source,
                    }
                })?;
                if stream.len() != BODY_SIZE {
                    let actual = stream.len();
                    let mut tmp_s = stream;
                    zeroize_slice(&mut tmp_s);
                    zeroize_slice(&mut k8);
                    return Err(RepackError::InvalidSize {
                        label: "XOR body stream",
                        expected: BODY_SIZE,
                        actual,
                    });
                }
                Ok(LoadedKeyMaterial::StreamAndK8 { stream, k8 })
            }
            KeyMaterialInput::KeyJson { json_path } => {
                if !json_path.is_file() {
                    return Err(RepackError::NotAFile(json_path.clone()));
                }
                let mut raw_text = std::fs::read_to_string(json_path).map_err(|source| {
                    RepackError::Io {
                        path: json_path.clone(),
                        source,
                    }
                })?;
                let parsed_res: Result<KeyJsonSchema, _> = serde_json::from_str(&raw_text);
                // Scrub raw text buffer immediately after parsing.
                unsafe {
                    zeroize_slice(raw_text.as_bytes_mut());
                }
                let mut parsed = parsed_res.map_err(|_| {
                    RepackError::InvalidKeyJson(
                        "JSON must contain string fields 'aes_key', 'ctr_iv', and 'digest_suffix'"
                            .to_string(),
                    )
                })?;
                let aes_key_res = decode_exact_hex::<AES_KEY_SIZE>("aes_key", &parsed.aes_key);
                let ctr_iv_res = decode_exact_hex::<CTR_IV_SIZE>("ctr_iv", &parsed.ctr_iv);
                let k8_res = decode_exact_hex::<K8_SIZE>("digest_suffix", &parsed.digest_suffix);
                unsafe {
                    zeroize_slice(parsed.aes_key.as_bytes_mut());
                    zeroize_slice(parsed.ctr_iv.as_bytes_mut());
                    zeroize_slice(parsed.digest_suffix.as_bytes_mut());
                }
                let aes_key = aes_key_res?;
                let ctr_iv = ctr_iv_res?;
                let k8 = k8_res?;
                Ok(LoadedKeyMaterial::Aes256Ctr {
                    aes_key,
                    ctr_iv,
                    k8,
                })
            }
            KeyMaterialInput::InlineAes256Ctr {
                aes_key_hex,
                ctr_iv_hex,
                digest_suffix_hex,
            } => {
                let aes_key = decode_exact_hex::<AES_KEY_SIZE>("aes_key", aes_key_hex.as_str())?;
                let ctr_iv = decode_exact_hex::<CTR_IV_SIZE>("ctr_iv", ctr_iv_hex.as_str())?;
                let k8 = decode_exact_hex::<K8_SIZE>("digest_suffix", digest_suffix_hex.as_str())?;
                Ok(LoadedKeyMaterial::Aes256Ctr {
                    aes_key,
                    ctr_iv,
                    k8,
                })
            }
        }
    }

    pub fn mode(&self) -> KeyMaterialMode {
        match self {
            LoadedKeyMaterial::StreamAndK8 { .. } => KeyMaterialMode::StreamAndK8,
            LoadedKeyMaterial::Aes256Ctr { .. } => KeyMaterialMode::KeyJson,
        }
    }

    pub(crate) fn k8(&self) -> &[u8; K8_SIZE] {
        match self {
            LoadedKeyMaterial::StreamAndK8 { k8, .. } => k8,
            LoadedKeyMaterial::Aes256Ctr { k8, .. } => k8,
        }
    }

    /// Encode or decode a Zf package body in place.
    ///
    /// Both XOR-stream and AES-256-CTR are involutions (encode == decode).
    /// For AES-256-CTR, the first 32 bytes (`0x20 * 32` plaintext prefix) are
    /// left untouched while the CTR keystream advances by 32 bytes (2 blocks),
    /// matching `key-material/verify.py::transform`.
    pub fn transform_body_in_place(&self, buf: &mut [u8]) -> Result<(), RepackError> {
        match self {
            LoadedKeyMaterial::StreamAndK8 { stream, .. } => {
                if buf.len() != stream.len() {
                    return Err(RepackError::InvalidSize {
                        label: "package body",
                        expected: stream.len(),
                        actual: buf.len(),
                    });
                }
                // Fast 8-byte XOR loop followed by trailing bytes.
                let chunks = buf.len() / 8;
                for i in 0..chunks {
                    let off = i * 8;
                    let a = u64::from_ne_bytes(buf[off..off + 8].try_into().unwrap());
                    let b = u64::from_ne_bytes(stream[off..off + 8].try_into().unwrap());
                    buf[off..off + 8].copy_from_slice(&(a ^ b).to_ne_bytes());
                }
                for i in (chunks * 8)..buf.len() {
                    buf[i] ^= stream[i];
                }
                Ok(())
            }
            LoadedKeyMaterial::Aes256Ctr {
                aes_key, ctr_iv, ..
            } => {
                if buf.len() < 32 {
                    return Err(RepackError::InvalidContainer(
                        "body shorter than 32-byte unencrypted prefix".to_string(),
                    ));
                }
                let mut cipher = Aes256Ctr::new(aes_key.into(), ctr_iv.into());
                let mut skip = [0u8; 32];
                cipher.apply_keystream(&mut skip);
                zeroize_slice(&mut skip);
                cipher.apply_keystream(&mut buf[32..]);
                Ok(())
            }
        }
    }

    pub fn transform_body(&self, input: &[u8]) -> Result<Vec<u8>, RepackError> {
        let mut out = input.to_vec();
        self.transform_body_in_place(&mut out)?;
        Ok(out)
    }

    pub fn body_digest(&self, plaintext_body: &[u8]) -> [u8; 20] {
        sha1_body_with_k8(plaintext_body, self.k8())
    }
}

/// Non-sensitive validation summary for a Key JSON file.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct KeyJsonProbe {
    pub valid: bool,
    pub aes_key_bytes: usize,
    pub ctr_iv_bytes: usize,
    pub digest_suffix_bytes: usize,
}

pub fn probe_key_json(path: &Path) -> Result<KeyJsonProbe, RepackError> {
    let loaded = LoadedKeyMaterial::load(&KeyMaterialInput::KeyJson {
        json_path: path.to_path_buf(),
    })?;
    drop(loaded);
    Ok(KeyJsonProbe {
        valid: true,
        aes_key_bytes: AES_KEY_SIZE,
        ctr_iv_bytes: CTR_IV_SIZE,
        digest_suffix_bytes: K8_SIZE,
    })
}

/// Exact verdict strings emitted by zero-secret key validation.
pub const KEY_PASS_STATUS: &str = "KEY PASS";
pub const KEY_FAIL_STATUS: &str = "KEY FAIL";

/// Per-key-component validation check (never contains key bytes).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct KeyComponentCheck {
    pub key_name: String,
    pub passed: bool,
    pub detail: String,
}

/// Zero-secret cryptographic validation report for a single key material input.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct KeyValidationReport {
    /// `"KEY PASS"` iff every key component passed; `"KEY FAIL"` if any one failed.
    pub status: String,
    pub passed: bool,
    pub mode: KeyMaterialMode,
    pub stock_package_verified: bool,
    pub cipher_key_ok: bool,
    pub digest_suffix_ok: bool,
    pub checks: Vec<KeyComponentCheck>,
}

/// Aggregated validation report across one or more user-supplied key material inputs.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MultiKeyValidationReport {
    /// `"KEY PASS"` iff every supplied key input and component passed; `"KEY FAIL"` if any one failed.
    pub status: String,
    pub passed: bool,
    pub total_checked: usize,
    pub passed_count: usize,
    pub failed_count: usize,
    pub results: Vec<KeyValidationReport>,
}

pub(crate) struct ValidationAnchor<'a> {
    pub package_size: usize,
    pub package_sha256: &'a str,
    pub body_sha256: &'a str,
    pub eg_offset: usize,
    pub eg_size: usize,
    pub eg_sha256: &'a str,
    pub verify_container: bool,
}

fn verify_package_anchor(raw: &[u8], anchor: &ValidationAnchor<'_>) -> Result<(), RepackError> {
    if raw.len() != anchor.package_size {
        return Err(RepackError::InvalidSize {
            label: "stock Z_f_0301.bin",
            expected: anchor.package_size,
            actual: raw.len(),
        });
    }
    if raw.len() < BODY_OFFSET || raw[..4] != PACKAGE_MAGIC {
        return Err(RepackError::InvalidMagic(hex::encode(
            &raw[..raw.len().min(4)],
        )));
    }
    if !check_header_reversed_32b(raw) {
        return Err(RepackError::HeaderReversedFieldMismatch);
    }
    let mut header_digest = [0u8; 20];
    header_digest.copy_from_slice(&raw[HEADER_DIGEST_START..HEADER_DIGEST_END]);
    if lcg_tail(&header_digest) != raw[HEADER_TAIL_START..HEADER_TAIL_END] {
        return Err(RepackError::StockLcgTailMismatch);
    }
    let actual_sha = sha256_hex(raw);
    if actual_sha != anchor.package_sha256 {
        return Err(RepackError::StockPackageShaMismatch {
            expected: anchor.package_sha256.to_string(),
            actual: actual_sha,
        });
    }
    Ok(())
}

pub(crate) fn validate_key_material_against_anchor(
    key_input: &KeyMaterialInput,
    stock_raw: &[u8],
    anchor: &ValidationAnchor<'_>,
) -> KeyValidationReport {
    let mode = key_input.mode();
    let loaded = match LoadedKeyMaterial::load(key_input) {
        Ok(k) => k,
        Err(e) => {
            return KeyValidationReport {
                status: KEY_FAIL_STATUS.to_string(),
                passed: false,
                mode,
                stock_package_verified: true,
                cipher_key_ok: false,
                digest_suffix_ok: false,
                checks: vec![KeyComponentCheck {
                    key_name: match mode {
                        KeyMaterialMode::KeyJson => "key_json".to_string(),
                        KeyMaterialMode::StreamAndK8 => "stream_and_k8".to_string(),
                    },
                    passed: false,
                    detail: e.to_string(),
                }],
            };
        }
    };

    let mut checks = Vec::new();
    let mut body = stock_raw[BODY_OFFSET..].to_vec();
    let transform_res = loaded.transform_body_in_place(&mut body);

    let cipher_key_ok = match transform_res {
        Ok(()) => {
            let body_sha_ok = sha256_hex(&body) == anchor.body_sha256;
            let container_ok = if anchor.verify_container {
                inspect_body(&body, true).is_ok()
            } else {
                true
            };
            let eg_sha_ok = body
                .get(anchor.eg_offset..anchor.eg_offset + anchor.eg_size)
                .map(|eg| sha256_hex(eg) == anchor.eg_sha256)
                .unwrap_or(false);
            body_sha_ok && container_ok && eg_sha_ok
        }
        Err(_) => false,
    };

    match mode {
        KeyMaterialMode::KeyJson => {
            checks.push(KeyComponentCheck {
                key_name: "aes_key + ctr_iv".to_string(),
                passed: cipher_key_ok,
                detail: if cipher_key_ok {
                    "AES-256-CTR body decode matches stock body/EG SHA-256 and container CRCs"
                        .to_string()
                } else {
                    "KEY FAIL: aes_key or ctr_iv failed to decode stock package body".to_string()
                },
            });
        }
        KeyMaterialMode::StreamAndK8 => {
            checks.push(KeyComponentCheck {
                key_name: "xor_stream".to_string(),
                passed: cipher_key_ok,
                detail: if cipher_key_ok {
                    "XOR body stream matches stock body/EG SHA-256 and container CRCs".to_string()
                } else {
                    "KEY FAIL: xor_stream failed to decode stock package body".to_string()
                },
            });
        }
    }

    let digest_suffix_ok = if cipher_key_ok {
        let computed = loaded.body_digest(&body);
        let header_ok = computed == stock_raw[HEADER_DIGEST_START..HEADER_DIGEST_END];
        let tail_ok = lcg_tail(&computed) == stock_raw[HEADER_TAIL_START..HEADER_TAIL_END];
        header_ok && tail_ok
    } else {
        false
    };

    checks.push(KeyComponentCheck {
        key_name: "digest_suffix (K8)".to_string(),
        passed: digest_suffix_ok,
        detail: if digest_suffix_ok {
            "SHA-1(plaintext_body || K8) and LCG tail match stock package header".to_string()
        } else if !cipher_key_ok {
            "KEY FAIL: digest_suffix (K8) could not be verified because body decryption failed"
                .to_string()
        } else {
            "KEY FAIL: digest_suffix (K8) mismatch against stock header SHA-1 digest".to_string()
        },
    });

    zeroize_slice(&mut body);
    drop(loaded);

    let passed = cipher_key_ok && digest_suffix_ok && checks.iter().all(|c| c.passed);
    KeyValidationReport {
        status: if passed {
            KEY_PASS_STATUS.to_string()
        } else {
            KEY_FAIL_STATUS.to_string()
        },
        passed,
        mode,
        stock_package_verified: true,
        cipher_key_ok,
        digest_suffix_ok,
        checks,
    }
}

/// Cryptographically validate user-supplied key material against official stock `Z_f_0301.bin`
/// without embedding any key material in the repository.
///
/// Returns `KEY FAIL` (`report.passed == false`) if any one key component (`aes_key`, `ctr_iv`,
/// `digest_suffix`/K8, or `xor_stream`) is malformed or fails verification.
pub fn validate_key_material(
    key_input: &KeyMaterialInput,
    stock_package_path: &Path,
) -> Result<KeyValidationReport, RepackError> {
    let report = validate_key_materials(std::slice::from_ref(key_input), stock_package_path)?;
    Ok(report.results.into_iter().next().unwrap())
}

/// Cryptographically validate one or more user-supplied key material inputs against official
/// stock `Z_f_0301.bin`. Overall status is `"KEY FAIL"` if any one key input or key component fails.
pub fn validate_key_materials(
    key_inputs: &[KeyMaterialInput],
    stock_package_path: &Path,
) -> Result<MultiKeyValidationReport, RepackError> {
    if key_inputs.is_empty() {
        return Err(RepackError::InvalidKeyJson(
            "at least one key material input is required for validation".to_string(),
        ));
    }
    if !stock_package_path.is_file() {
        return Err(RepackError::NotAFile(stock_package_path.to_path_buf()));
    }
    let meta = std::fs::metadata(stock_package_path).map_err(|source| RepackError::Io {
        path: stock_package_path.to_path_buf(),
        source,
    })?;
    if meta.len() as usize != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "stock Z_f_0301.bin",
            expected: PACKAGE_SIZE,
            actual: meta.len() as usize,
        });
    }
    let stock_raw = std::fs::read(stock_package_path).map_err(|source| RepackError::Io {
        path: stock_package_path.to_path_buf(),
        source,
    })?;
    let anchor = ValidationAnchor {
        package_size: PACKAGE_SIZE,
        package_sha256: STOCK_PACKAGE_SHA256,
        body_sha256: STOCK_BODY_SHA256,
        eg_offset: EG_BODY_OFFSET,
        eg_size: EG_SIZE_WITH_CRC,
        eg_sha256: STOCK_EG_SHA256,
        verify_container: true,
    };
    verify_package_anchor(&stock_raw, &anchor)?;

    let results: Vec<KeyValidationReport> = key_inputs
        .iter()
        .map(|ki| validate_key_material_against_anchor(ki, &stock_raw, &anchor))
        .collect();
    let passed_count = results.iter().filter(|r| r.passed).count();
    let failed_count = results.len() - passed_count;
    let passed = failed_count == 0 && !results.is_empty();

    Ok(MultiKeyValidationReport {
        status: if passed {
            KEY_PASS_STATUS.to_string()
        } else {
            KEY_FAIL_STATUS.to_string()
        },
        passed,
        total_checked: results.len(),
        passed_count,
        failed_count,
        results,
    })
}
