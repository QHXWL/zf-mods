//! Self-contained Nikon Zf C 3.01 `zf-mods` mod-building & pair-verification engine.
//!
//! Embeds the deterministic `ZFMLIB02` **Minimum-Base + 8-Selectable-Bank + 7-Slot Multi-Variant AF** library:
//! - Mandatory default base (`base-essentials`, always active — the Minimum Mod, 10 features):
//!   `00-platform` (Fenestra), `01-language`, `22-battery`, `29-focal-length`, `19-pixel-shift`,
//!   `26-shutter-sound`, `28-localization`, `30-menus`, `31-settings`, `32-runtime`.
//! - 8 cohesive zero-conflict selectable banks (toggle ANY `0..=8` on top of `base-essentials` -> 256 valid builds, 64 glue masks `00..63`):
//!   1. `photo-shooting`    (`glue_bit = Some(0)`): `16-image-area`, `17-burst`, `18-hplus-fps`, `27-sub1s-interval`, `48-date-stamp`
//!   2. `video-log`         (`glue_bit = Some(1)`): `10-video-core`, `11-nraw`, `12-open-gate`, `13-prores`, `14-video-quality`, `15-log`, `23-log-nr`, `21-desqueeze`, `34-5k4`, `46-vertical-video`
//!   3. `focus-lens`        (`glue_bit = Some(2)`): `38-noncpu-mf-assist`, `40-focus-box-color`, `47-spaf-subject-detection`, `50-face-priority`, `51-ai-af`
//!   4. `controls-picctrl`  (`glue_bit = Some(3)`): `35-picctrl`, `36-delete-button`, `37-auto-unlock`, `39-hide-creative20`, `45-clean-nef-grain`, `49-imenu-page2`
//!   5. `shutter-shield`    (`glue_bit = Some(4)`): `42-shutter-shield`
//!   6. `focus-spoof`       (`glue_bit = Some(5)`): `41-focus-spoof`
//!   7. `qwerty-keyboard`   (pure additive): `43-qwerty-keyboard`
//!   8. `af-models`         (pure additive): `33-afmodels`, backed by 7 NOR slots × 16 binary XOR variants!
//!
//! Supports custom key-authenticated builds plus Z8 v0.4.0-grade independent pair verification (`verify_pair`):
//! 1. [`ModBuildMode::CustomWithKey`]: build any of the 256 bank combinations (from Minimum Mod
//!    `base-essentials` alone up to full release), any per-slot AF variant selection across all 7
//!    NOR slots, and any `XX.YY.ZZ` target version directly onto the decrypted stock EG with dynamic
//!    W2 boot-copy endpoint computation at `0x41147D80`, recomputing EG CRC-16, directory label,
//!    body CRC-16, `SHA-1(body || K8)`, LCG tail, stock input-unchanged re-hash, and `verify_pair`.
//! 2. [`ModBuildMode::FullReleaseStockOnly`]: legacy enum variant retained for JSON/CLI serde
//!    compatibility; all SD-card `Z_f_0301.bin` builds now require runtime key material (`key_material: Some(_)`),
//!    while keyless flashing uses the USB SAPP direct NOR route (`build_eg_from_stock_eg`).
//!
//! Zero private keys, AES keys, IVs/counters, K8 digest suffixes, or raw stock Nikon bytes
//! are stored in this module or its embedded `.zfm` container.

use std::collections::{BTreeMap, HashMap, HashSet};
use std::fs;
use std::io::{Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

use flate2::read::ZlibDecoder;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

use crate::constants::{
    AUTH_STATUS, BASE_VERSION, BODY_OFFSET, BODY_SIZE, EG_BODY_OFFSET, EG_LABEL_LEN,
    EG_LABEL_OFFSET, EG_PAYLOAD_SIZE, EG_SIZE_WITH_CRC, HEADER_DIGEST_END, HEADER_DIGEST_START,
    HEADER_TAIL_END, HEADER_TAIL_START, MODEL_NAME, PACKAGE_MAGIC, PACKAGE_SIZE, STOCK_BODY_SHA256,
    STOCK_EG_LABEL, STOCK_EG_SHA256, STOCK_PACKAGE_SHA256, TARGET_ID, VERSION_PREFIX,
    VERSION_RECORD_LEN, VERSION_SITES,
};
use crate::container::inspect_body;
use crate::crypto::{
    crc16_xmodem, lcg_tail, sha256_file, sha256_hex, KeyMaterialInput, LoadedKeyMaterial,
};
use crate::eg::{
    directory_label_for_version, eg_filename_for_version, inspect_eg_bytes, validate_version_str,
};
use crate::error::RepackError;
use crate::stock_repair::clean_eg;
use crate::wifi_region::{self, WIFI_REGION_ID};
use crate::repack::{
    check_header_reversed_32b, ensure_safe_output_dir, write_file_create_new, ProgressEvent,
};

/// The release this app belongs to, as shown to the user. Receipts keep the tag of the library.
pub const RELEASE: &str = concat!("v", env!("CARGO_PKG_VERSION"));

const EMBEDDED_LIBRARY_ZFM: &[u8] = include_bytes!("../../../embedded/zf-mods-library.zfm");
const CONTAINER_MAGIC: &[u8; 8] = b"ZFMLIB02";
const EG_PACKAGE_OFFSET: usize = BODY_OFFSET + EG_BODY_OFFSET; // 0x8E334
const CODE_BASE: u64 = 0x4016_0000;
const DATA_THRESHOLD: u64 = 0xA000_0000;
const DATA_DELTA: u64 = 0x9_FE09_1000;
const STOCK_VERSION_STR: &str = "03.01.00";
const MOD_RECEIPT_SCHEMA: &str = "zf-fw-repacker.zf-c301.mod-build/v2";

pub const BASE_BANK_ID: &str = "base-essentials";
pub const AF_BANK_ID: &str = "af-models";
pub const W2_SITE_VA: u64 = 0x4114_7D80;
pub const W2_STOCK_END: u64 = 0x408D_3EF0;
pub const W2_LIMIT: u64 = 0x40A0_0000;

// =============================================================================
// Public API Data Types
// =============================================================================

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FeatureCategory {
    Platform,
    Photo,
    Burst,
    Video,
    MenusAndControls,
    ModelsAndRuntime,
}

impl FeatureCategory {
    pub fn label(self) -> &'static str {
        match self {
            FeatureCategory::Platform => "Platform & Language",
            FeatureCategory::Photo => "Photo & Exposure",
            FeatureCategory::Burst => "Burst & Pre-Capture",
            FeatureCategory::Video => "Video & Log",
            FeatureCategory::MenusAndControls => "Menus & Controls",
            FeatureCategory::ModelsAndRuntime => "AF Models & Runtime",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct OfficialVersionHashes {
    pub package_sha256: String,
    pub eg_sha256: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BankFeatureSummary {
    pub id: String,
    pub title: String,
    pub records: usize,
    pub bytes: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FeatureBankDescriptor {
    pub id: String,
    pub name: String,
    pub tagline: String,
    pub description: String,
    /// `true` for the locked-ON mandatory default base (`base-essentials`, Minimum Mod),
    /// `false` for the selectable zero-conflict banks.
    pub required: bool,
    pub glue_bit: Option<u8>,
    pub is_pure_additive: bool,
    pub w2_max: u64,
    pub invariant_records: usize,
    pub invariant_bytes: usize,
    pub features: Vec<BankFeatureSummary>,
    pub antirequisite_modules: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AfVariantInfo {
    pub id: String,
    pub label: String,
    pub filename: String,
    pub role: String,
    pub best_for: String,
    pub strengths: String,
    pub tradeoffs: String,
    pub latency_delta: String,
    #[serde(default)]
    pub source_author: String,
    #[serde(default)]
    pub source_repo: String,
    pub is_default: bool,
    pub is_stock: bool,
    pub file_sha256: String,
    pub bytes_patched: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AfSlotDescriptor {
    pub id: String,
    pub name: String,
    pub engine: String,
    pub input_size: String,
    pub nor_va: u64,
    pub default_variant: String,
    pub variants: Vec<AfVariantInfo>,
}

/// Per-slot EXPEED 7 AF model variant selection across all 7 NOR slots.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AfModelSelection {
    pub slots: BTreeMap<String, String>,
}

impl AfModelSelection {
    /// Recommended defaults across all 7 NOR slots (Hayes E7.5-preview Bird + YCX81 slots).
    pub fn default_recommended() -> Self {
        let mut slots = BTreeMap::new();
        slots.insert("people".to_string(), "opt".to_string());
        slots.insert("animal".to_string(), "opt".to_string());
        slots.insert("bird".to_string(), "e75_preview".to_string());
        slots.insert("vehicle".to_string(), "opt".to_string());
        slots.insert("airplane".to_string(), "opt".to_string());
        slots.insert("auto_animal".to_string(), "v2".to_string());
        slots.insert("auto_vehicle".to_string(), "v2".to_string());
        Self { slots }
    }

    /// Stock Nikon C 3.01 weights across all 7 NOR slots (0 AF bytes modified).
    pub fn all_stock() -> Self {
        let mut slots = BTreeMap::new();
        for sid in [
            "people",
            "animal",
            "bird",
            "vehicle",
            "airplane",
            "auto_animal",
            "auto_vehicle",
        ] {
            slots.insert(sid.to_string(), "stock".to_string());
        }
        Self { slots }
    }

    pub fn is_default_recommended(&self) -> bool {
        let def = Self::default_recommended();
        def.slots.iter().all(|(k, v)| self.variant_for(k) == v.as_str())
            && self.slots.keys().all(|k| def.slots.contains_key(k))
    }

    pub fn any_non_stock(&self) -> bool {
        let def = Self::default_recommended();
        def.slots.keys().any(|k| self.variant_for(k) != "stock")
    }

    pub fn variant_for<'a>(&'a self, slot_id: &str) -> &'a str {
        if let Some(v) = self.slots.get(slot_id) {
            v.as_str()
        } else {
            match slot_id {
                "bird" => "e75_preview",
                "auto_animal" | "auto_vehicle" => "v2",
                "people" | "animal" | "vehicle" | "airplane" => "opt",
                _ => "stock",
            }
        }
    }

    pub fn set(&mut self, slot_id: impl Into<String>, variant_id: impl Into<String>) {
        self.slots.insert(slot_id.into(), variant_id.into());
    }

    /// Parse comma-separated `slot=variant` overrides (e.g. `"bird=v3_cal,vehicle=cal"`)
    /// layered onto `default_recommended()`, validating every slot and variant against the
    /// embedded `ZFMLIB02` library.
    pub fn parse_overrides(spec: &str) -> Result<Self, RepackError> {
        let mut sel = Self::default_recommended();
        for part in spec.split(',') {
            let trimmed = part.trim();
            if trimmed.is_empty() {
                continue;
            }
            let (slot, variant) = trimmed.split_once('=').ok_or_else(|| {
                RepackError::ModSelection(format!(
                    "invalid --af override '{trimmed}': expected slot=variant (e.g. bird=v3_cal)"
                ))
            })?;
            sel.set(slot.trim().to_string(), variant.trim().to_string());
        }
        validate_af_selection(&sel)?;
        Ok(sel)
    }
}

impl Default for AfModelSelection {
    fn default() -> Self {
        Self::default_recommended()
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FeatureDescriptor {
    pub id: String,
    pub title: String,
    pub bank_id: String,
    pub category: FeatureCategory,
    pub records: usize,
    pub bytes: usize,
    pub sha256: String,
    pub summary: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EmbeddedLibraryInfo {
    pub tag: String,
    pub base_bank_id: String,
    pub index_sha256: String,
    pub stock_package_sha256: String,
    pub stock_eg_sha256: String,
    pub official_versions: BTreeMap<String, OfficialVersionHashes>,
    pub banks: Vec<FeatureBankDescriptor>,
    pub af_slots: Vec<AfSlotDescriptor>,
    pub features: Vec<FeatureDescriptor>,
    pub antirequisite_modules: BTreeMap<String, String>,
    pub release_hashes_text: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ResolvedBankSelection {
    /// Canonical ordered list of active banks (always starts with `"base-essentials"`).
    pub selected_banks: Vec<String>,
    /// Canonical ordered list of selected optional banks (`0..=N`).
    pub selected_optional_banks: Vec<String>,
    /// True when all banks (`base-essentials` + all selectable banks) are active.
    pub all_banks_selected: bool,
    /// True when ONLY `base-essentials` is active (0 optional banks — Minimum Mod).
    pub is_minimum_mod: bool,
    /// Bitmask over all glue-participating banks (`0..2^G`, `0..=63` for 6 glue banks).
    pub glue_mask: u8,
    pub effective_w2_end: u64,
    pub needs_w2_patch: bool,
    pub total_features: usize,
    pub resolved_features: Vec<String>,
    pub total_records: usize,
    pub total_changed_bytes: usize,
    pub antirequisite_warnings: Vec<String>,
    pub official_hash_applicable: bool,
    /// Wi-Fi region to write, or `None` to keep the camera's own.
    pub wifi_region: Option<String>,
}

impl ResolvedBankSelection {
    /// Add the Wi-Fi region patch. The result is then no official release and no Minimum Mod.
    pub fn with_wifi_region(mut self, region: Option<&str>) -> Result<Self, RepackError> {
        if let Some(region) = region {
            wifi_region::validate_wifi_region(region)?;
            self.wifi_region = Some(region.into());
            self.all_banks_selected = false;
            self.official_hash_applicable = false;
            self.is_minimum_mod = false;
            self.resolved_features.push(WIFI_REGION_ID.into());
            self.total_features += 1;
            self.total_records += 1;
            self.total_changed_bytes += wifi_region::SIZE;
        }
        Ok(self)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ModBuildMode {
    /// Legacy enum variant retained for serde compatibility; all SD-card package builds require runtime key material.
    FullReleaseStockOnly,
    /// Build any of the 256 bank combinations (Minimum Mod up to full release), custom AF variants,
    /// and/or custom `XX.YY.ZZ` version using user-supplied runtime key material.
    CustomWithKey,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VerificationStep {
    pub step: u8,
    pub name: String,
    pub passed: bool,
    pub detail: String,
    pub sha256: Option<String>,
}

#[derive(Debug, Clone)]
pub struct BankBuildRequest {
    pub stock_package_path: PathBuf,
    pub mode: ModBuildMode,
    pub target_version: String,
    /// Selectable bank IDs (`0..=8`). `"base-essentials"` is always active automatically whether
    /// passed or omitted (empty slice or `["base-essentials"]` builds the Minimum Mod).
    pub selected_banks: Vec<String>,
    /// Per-slot AF model variant selection (used when `"af-models"` is active; defaults to recommended).
    pub af_selection: AfModelSelection,
    pub wifi_region: Option<String>,
    pub key_material: Option<KeyMaterialInput>,
    pub emit_eg: bool,
    pub output_dir: PathBuf,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ModBuildReceipt {
    pub schema: String,
    pub target: String,
    pub model: String,
    pub base_version: String,
    pub library_tag: String,
    pub library_index_sha256: String,
    pub mode: ModBuildMode,
    pub target_version: String,
    pub directory_label: String,
    pub status: String,
    pub flashable: bool,
    pub outer_authentication_applied: bool,
    pub official_hash_matched: Option<bool>,
    pub expected_official_package_sha256: Option<String>,
    pub expected_official_eg_sha256: Option<String>,
    pub is_full_release: bool,
    pub is_minimum_mod: bool,
    pub output_dir: PathBuf,
    pub output_package_path: PathBuf,
    pub output_eg_path: Option<PathBuf>,
    pub receipt_path: PathBuf,
    pub sha256sums_path: PathBuf,
    pub stock_package_sha256: String,
    pub package_sha256: String,
    pub eg_sha256: Option<String>,
    pub selected_banks: Vec<String>,
    pub selected_optional_banks: Vec<String>,
    pub af_selection: Option<AfModelSelection>,
    #[serde(default)]
    pub wifi_region: Option<String>,
    pub glue_mask: u8,
    pub effective_w2_end: String,
    pub resolved_features: Vec<String>,
    pub antirequisite_warnings: Vec<String>,
    pub total_records_applied: usize,
    pub total_bytes_patched: usize,
    pub input_unchanged_during_build: bool,
    pub other_modules_preserved: bool,
    pub all_non_patch_eg_bytes_preserved: bool,
    pub steps: Vec<VerificationStep>,
    pub safety_notices: Vec<String>,
}

#[derive(Debug, Clone)]
pub struct VerifyPairRequest {
    pub stock_package_path: PathBuf,
    pub candidate_package_path: PathBuf,
    pub key_material: Option<KeyMaterialInput>,
    /// Optional bank selection (`0..=8` selectable banks; `base-essentials` is always implied).
    /// When `None` without key material, defaults to all 8 selectable banks (full 40-feature release).
    pub expected_banks: Option<Vec<String>>,
    /// Optional AF model variant selection (defaults to `AfModelSelection::default_recommended()`).
    pub expected_af_selection: Option<AfModelSelection>,
    /// Wi-Fi region the candidate must hold. `None`: it must hold Nikon's own instruction.
    pub expected_wifi_region: Option<String>,
    /// Optional expected target version (`XX.YY.ZZ`).
    pub expected_version: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PairVerificationReport {
    pub passed: bool,
    pub stock_package_sha256: String,
    pub candidate_package_sha256: String,
    pub stock_eg_sha256: Option<String>,
    pub candidate_eg_sha256: Option<String>,
    pub decrypted_verification: bool,
    pub target_version: Option<String>,
    pub directory_label: Option<String>,
    pub selected_banks: Option<Vec<String>>,
    pub af_selection: Option<AfModelSelection>,
    #[serde(default)]
    pub wifi_region: Option<String>,
    pub glue_mask: Option<u8>,
    pub effective_w2_end: Option<String>,
    pub header_invariants_ok: bool,
    pub k8_digest_ok: Option<bool>,
    pub lcg_tail_ok: bool,
    pub all_five_component_crcs_ok: Option<bool>,
    pub body_crc_ok: Option<bool>,
    pub eg_crc_ok: Option<bool>,
    pub version_sites_ok: Option<bool>,
    pub other_modules_preserved: bool,
    pub all_non_patch_eg_bytes_preserved: bool,
    pub expected_patch_bytes_matched: Option<bool>,
    pub unexpected_diff_bytes: usize,
    pub accounted_eg_patch_bytes: usize,
    pub official_hash_matched: Option<bool>,
    pub steps: Vec<VerificationStep>,
}

// =============================================================================
// Internal ZFMLIB02 Container & JSON Schemas
// =============================================================================

#[derive(Debug, Clone, Deserialize)]
struct BankHeaderJson {
    id: String,
    name: String,
    tagline: String,
    description: String,
    required: bool,
    glue_bit: Option<u8>,
    is_pure_additive: bool,
    #[serde(default)]
    uses_af_slots: bool,
    w2_max: u64,
    invariant_records: usize,
    invariant_bytes: usize,
    sha256: String,
    features: Vec<BankFeatureSummary>,
    antirequisite_modules: Vec<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub(crate) struct AfVariantHeaderJson {
    pub(crate) id: String,
    label: String,
    filename: String,
    role: String,
    best_for: String,
    strengths: String,
    tradeoffs: String,
    latency_delta: String,
    #[serde(default)]
    source_author: String,
    #[serde(default)]
    source_repo: String,
    is_default: bool,
    pub(crate) is_stock: bool,
    file_sha256: String,
    zbin_sha256: String,
    records: usize,
    bytes_patched: usize,
}

#[derive(Debug, Clone, Deserialize)]
pub(crate) struct AfSlotHeaderJson {
    pub(crate) id: String,
    pub(crate) name: String,
    engine: String,
    input_size: String,
    pub(crate) nor_va: u64,
    default_variant: String,
    pub(crate) variants: Vec<AfVariantHeaderJson>,
}

#[derive(Debug, Clone, Deserialize)]
pub(crate) struct ContainerHeaderJson {
    schema: String,
    tag: String,
    base_bank_id: String,
    index_sha256: String,
    stock_package_sha256: String,
    stock_eg_sha256: String,
    versions: BTreeMap<String, OfficialVersionHashes>,
    banks: Vec<BankHeaderJson>,
    pub(crate) af_slots: Vec<AfSlotHeaderJson>,
    glue_w2_max: Vec<u64>,
    glue_records: Vec<usize>,
    glue_bytes: Vec<usize>,
    glue_sha256: Vec<String>,
    antirequisite_modules: BTreeMap<String, String>,
    release_hashes_text: String,
    w2_site_va: u64,
    w2_stock_end: u64,
    w2_limit: u64,
}

#[derive(Debug, Clone, Deserialize)]
struct LibraryIndexJson {
    schema: String,
    stock_eg_sha256: String,
    stock_package_sha256: String,
    features: Vec<LibraryFeatureEntryJson>,
    versions: BTreeMap<String, LibraryVersionEntryJson>,
}

#[derive(Debug, Clone, Deserialize)]
struct LibraryFeatureEntryJson {
    id: String,
    title: String,
    records: usize,
    bytes: usize,
    sha256: String,
}

#[derive(Debug, Clone, Deserialize)]
#[allow(dead_code)]
struct LibraryVersionEntryJson {
    eg_sha256: String,
    package_sha256: String,
    fields: Vec<(usize, String)>,
}

/// `[va_hex, len, old_sha16, mask_hex]`
pub(crate) type XorRecord = (String, usize, String, String);
/// `[record, offset in it, EG offset, len]`: bytes that the mod repeats from another place in Nikon's
/// firmware. The mask is zero there, and the bytes come from the user's own firmware.
type StockCopy = (usize, usize, usize, usize);

#[derive(Debug, Clone, Deserialize)]
struct BankPayloadJson {
    id: String,
    required: bool,
    glue_bit: Option<u8>,
    w2_max: u64,
    records: Vec<XorRecord>,
    #[serde(default)]
    copies: Vec<StockCopy>,
}

#[derive(Debug, Clone, Deserialize)]
struct GluePayloadJson {
    mask: u8,
    w2_max: u64,
    records: Vec<XorRecord>,
    #[serde(default)]
    copies: Vec<StockCopy>,
}

pub(crate) struct AfBinaryRecord {
    pub(crate) va: u64,
    preimage_sha8: [u8; 8],
    pub(crate) xor_bytes: Vec<u8>,
}

struct ContainerEntryMeta {
    name: String,
    raw_len: usize,
    raw_sha256: [u8; 32],
    comp_offset: usize,
    comp_len: usize,
}

pub(crate) struct LoadedContainer {
    pub(crate) header: ContainerHeaderJson,
    index: LibraryIndexJson,
    entries: Vec<ContainerEntryMeta>,
    entry_by_name: HashMap<String, usize>,
    bank_index_by_id: HashMap<String, usize>,
    af_slot_index_by_id: HashMap<String, usize>,
    info: EmbeddedLibraryInfo,
}

static EMBEDDED_CACHE: OnceLock<Result<LoadedContainer, String>> = OnceLock::new();

pub(crate) fn container() -> Result<&'static LoadedContainer, RepackError> {
    let cached = EMBEDDED_CACHE.get_or_init(|| parse_embedded_container(EMBEDDED_LIBRARY_ZFM));
    match cached {
        Ok(c) => Ok(c),
        Err(msg) => Err(RepackError::ModLibrary(msg.clone())),
    }
}

fn read_u16_le(data: &[u8], cursor: &mut usize) -> Result<u16, String> {
    let end = cursor
        .checked_add(2)
        .ok_or_else(|| "container cursor overflow".to_string())?;
    if end > data.len() {
        return Err("unexpected EOF reading u16 in ZFMLIB02 container".to_string());
    }
    let val = u16::from_le_bytes([data[*cursor], data[*cursor + 1]]);
    *cursor = end;
    Ok(val)
}

fn read_u32_le(data: &[u8], cursor: &mut usize) -> Result<u32, String> {
    let end = cursor
        .checked_add(4)
        .ok_or_else(|| "container cursor overflow".to_string())?;
    if end > data.len() {
        return Err("unexpected EOF reading u32 in ZFMLIB02 container".to_string());
    }
    let val = u32::from_le_bytes([
        data[*cursor],
        data[*cursor + 1],
        data[*cursor + 2],
        data[*cursor + 3],
    ]);
    *cursor = end;
    Ok(val)
}

fn read_u64_le(data: &[u8], cursor: &mut usize) -> Result<u64, String> {
    let end = cursor
        .checked_add(8)
        .ok_or_else(|| "container cursor overflow".to_string())?;
    if end > data.len() {
        return Err("unexpected EOF reading u64 in AF zbin".to_string());
    }
    let mut b = [0u8; 8];
    b.copy_from_slice(&data[*cursor..end]);
    *cursor = end;
    Ok(u64::from_le_bytes(b))
}

fn read_slice<'a>(data: &'a [u8], cursor: &mut usize, len: usize) -> Result<&'a [u8], String> {
    let end = cursor
        .checked_add(len)
        .ok_or_else(|| "container slice length overflow".to_string())?;
    if end > data.len() {
        return Err("unexpected EOF reading slice in ZFMLIB02 container".to_string());
    }
    let slice = &data[*cursor..end];
    *cursor = end;
    Ok(slice)
}

fn decompress_entry(entry: &ContainerEntryMeta) -> Result<Vec<u8>, RepackError> {
    let comp = &EMBEDDED_LIBRARY_ZFM[entry.comp_offset..entry.comp_offset + entry.comp_len];
    let mut decoder = ZlibDecoder::new(comp);
    let mut raw = Vec::with_capacity(entry.raw_len);
    decoder
        .read_to_end(&mut raw)
        .map_err(|e| RepackError::ModLibrary(format!("zlib decode failed for {}: {e}", entry.name)))?;
    if raw.len() != entry.raw_len {
        return Err(RepackError::ModLibrary(format!(
            "decompressed length mismatch for {}: expected {}, got {}",
            entry.name,
            entry.raw_len,
            raw.len()
        )));
    }
    let mut hasher = Sha256::new();
    hasher.update(&raw);
    let digest = hasher.finalize();
    if digest.as_slice() != entry.raw_sha256.as_slice() {
        return Err(RepackError::ModLibrary(format!(
            "SHA-256 mismatch for embedded entry {}: expected {}, got {}",
            entry.name,
            hex::encode(entry.raw_sha256),
            hex::encode(digest)
        )));
    }
    Ok(raw)
}

fn feature_metadata(id: &str, title: &str) -> (FeatureCategory, String) {
    match id {
        "00-platform" => (
            FeatureCategory::Platform,
            "Installs the Fenestra link81 runtime loader for card modules."
                .to_string(),
        ),
        "01-language" => (
            FeatureCategory::Platform,
            "Unlocks all 29 Nikon menu languages regardless of camera region.".to_string(),
        ),
        "16-image-area" => (
            FeatureCategory::Photo,
            "Adds the photo image areas HX, 4:3, 2.39:1 and 65:24, plus Auto DX crop controls."
                .to_string(),
        ),
        "22-battery" => (
            FeatureCategory::Photo,
            "Shows live numeric battery percentage directly in the shooting HUD and Setup toggle."
                .to_string(),
        ),
        "29-focal-length" => (
            FeatureCategory::Photo,
            "Displays live lens focal length readout on the shooting display with Setup menu toggle."
                .to_string(),
        ),
        "17-burst" => (
            FeatureCategory::Burst,
            "Unlocks high-speed frame capture and RAW pre-release burst capture modes.".to_string(),
        ),
        "18-hplus-fps" => (
            FeatureCategory::Burst,
            "Adds configurable Continuous H+ frame-rate selection.".to_string(),
        ),
        "19-pixel-shift" => (
            FeatureCategory::Photo,
            "Adds in-camera Pixel Shift multi-shot merge controls and UI hooks.".to_string(),
        ),
        "26-shutter-sound" => (
            FeatureCategory::Photo,
            "Plays your own shutter sound from the card and adds Electronic shutter as a choice of its own in d6 Shutter type.".to_string(),
        ),
        "27-sub1s-interval" => (
            FeatureCategory::Photo,
            "Unlocks sub-second (0.1–0.9 s) interval timer shooting intervals.".to_string(),
        ),
        "10-video-core" => (
            FeatureCategory::Video,
            "Expands movie file types, resolutions, and frame rates across video recording modes."
                .to_string(),
        ),
        "11-nraw" => (
            FeatureCategory::Video,
            "Enables internal N-RAW video recording, also to the microSD card (exFAT), and in-camera N-RAW playback.".to_string(),
        ),
        "12-open-gate" => (
            FeatureCategory::Video,
            "Unlocks 3:2 Open Gate full-sensor video recording and DX framing modes.".to_string(),
        ),
        "13-prores" => (
            FeatureCategory::Video,
            "Enables internal ProRes 422 and ProRes RAW video recording. ProRes RAW can now also go to the microSD card (exFAT).".to_string(),
        ),
        "14-video-quality" => (
            FeatureCategory::Video,
            "Adds bitrate/quality grade controls for N-RAW, ProRes, and H.265 video.".to_string(),
        ),
        "15-log" => (
            FeatureCategory::Video,
            "Adds hardened Sony S-Log3 (analytical S-Gamut3.Cine) and RED Log3G10 (ZR-adapted REDWideGamutRGB, unclamped curve & 2/2/1 H.265 signaling) with CPXS cache & View Assist concurrency fixes."
                .to_string(),
        ),
        "23-log-nr" => (
            FeatureCategory::Video,
            "Unlocks High ISO Noise Reduction controls when shooting in Log profiles.".to_string(),
        ),
        "21-desqueeze" => (
            FeatureCategory::Video,
            "Adds anamorphic live-view desqueeze ratios and aspect-ratio metadata recording."
                .to_string(),
        ),
        "28-localization" => (
            FeatureCategory::Platform,
            "Provides localized UI labels and clean English fallback for custom menu strings."
                .to_string(),
        ),
        "30-menus" => (
            FeatureCategory::MenusAndControls,
            "Integrates native Nikon menu pages, custom icons, and My Menu entries for mods."
                .to_string(),
        ),
        "31-settings" => (
            FeatureCategory::MenusAndControls,
            "Persists custom mod settings across power cycles and integrates with camera reset."
                .to_string(),
        ),
        "32-runtime" => (
            FeatureCategory::ModelsAndRuntime,
            "Applies shared EXPEED 7 runtime stability and W2 boot residency fixes.".to_string(),
        ),
        "33-afmodels" => (
            FeatureCategory::ModelsAndRuntime,
            "Replaces stock subject-detection weights with optimized EXPEED 7 AF models (Hayes E7.5-preview Bird + YCX81) across 7 NOR slots."
                .to_string(),
        ),
        "34-5k4" => (
            FeatureCategory::Video,
            "Unlocks 5.4K (5376x3024) H.265 and ProRes 422 video recording and playback."
                .to_string(),
        ),
        "35-picctrl" => (
            FeatureCategory::Photo,
            "Exposes Picture Control Cloud slots 1..9 in Manage Picture Control with stock logos/names."
                .to_string(),
        ),
        "36-delete-button" => (
            FeatureCategory::MenusAndControls,
            "Allows remapping the Delete button in f2 (photo) and g2 (movie) Custom Controls."
                .to_string(),
        ),
        "37-auto-unlock" => (
            FeatureCategory::Photo,
            "Unlocks Picture Controls (photo/video/HLG) and Shutter Type (d6) in AUTO mode (67 B in-place)."
                .to_string(),
        ),
        "38-noncpu-mf-assist" => (
            FeatureCategory::MenusAndControls,
            "Enables Non-CPU manual lens MF assist: focus confirmation triangle/circle, subject tracking box & green focus-box highlight."
                .to_string(),
        ),
        "39-hide-creative20" => (
            FeatureCategory::MenusAndControls,
            "Adds a Manage Picture Control runtime toggle to hide all 20 Creative Picture Controls (01 Dream..20 Carbon)."
                .to_string(),
        ),
        "40-focus-box-color" => (
            FeatureCategory::MenusAndControls,
            "Adds Custom Settings a10 Focus point display -> Focus point color (Red or White with black border)."
                .to_string(),
        ),
        "41-focus-spoof" => (
            FeatureCategory::MenusAndControls,
            "Adds Setup menu toggles above Battery info for unconditional 60 Hz Photo Live View (Movie-guarded) and 13-hook session-latched Z8 Z-mount lens body ID spoof."
                .to_string(),
        ),
        "42-shutter-shield" => (
            FeatureCategory::MenusAndControls,
            "Adds Setup menu toggles above Battery info to close the Rear shutter curtain on Power-Off (never Sleep/Standby) and electronic lens removal."
                .to_string(),
        ),
        "43-qwerty-keyboard" => (
            FeatureCategory::MenusAndControls,
            "Converts uppercase and lowercase on-screen keyboards (Image Comment, Copyright, Picture Control, Wi-Fi/FTP & IPTC) from ABCD to standard QWERTY."
                .to_string(),
        ),
        "45-clean-nef-grain" => (
            FeatureCategory::Photo,
            "Adds a Save grain in RAW toggle under Film grain options for clean NEF metadata."
                .to_string(),
        ),
        "46-vertical-video" => (
            FeatureCategory::Video,
            "Adds a 6-mode vertical video option (rotation flag in the file) in the Video recording menu."
                .to_string(),
        ),
        "47-spaf-subject-detection" => (
            FeatureCategory::MenusAndControls,
            "Adds Single-point AF subject detection (Off/On) under Custom Settings a Focus (a8). It shows the subject box; the lens still focuses on your own focus point."
                .to_string(),
        ),
        "48-date-stamp" => (
            FeatureCategory::Photo,
            "Adds a film-style 7-segment LED date stamp option for JPEGs only in the Photo shooting menu (6 formats, stamp color & film glow)."
                .to_string(),
        ),
        "49-imenu-page2" => (
            FeatureCategory::MenusAndControls,
            "Expands the Photo and Video i-Menu to two pages (24 customizable slots) with Store-B persistence."
                .to_string(),
        ),
        "50-face-priority" => (
            FeatureCategory::MenusAndControls,
            "Adds Face priority (Left/Right/Largest) and registered VIP face AF under Custom Settings a Focus (a8)."
                .to_string(),
        ),
        "51-ai-af" => (
            FeatureCategory::MenusAndControls,
            "Adds AI AF tracking policy, hysteresis, and detection threshold tuning under Custom Settings a Focus (a3)."
                .to_string(),
        ),
        _ => (FeatureCategory::Platform, title.to_string()),
    }
}

fn parse_embedded_container(data: &[u8]) -> Result<LoadedContainer, String> {
    let mut cursor = 0usize;
    let magic = read_slice(data, &mut cursor, 8)?;
    if magic != CONTAINER_MAGIC {
        return Err(format!(
            "invalid embedded library magic: expected {:?}, got {:?}",
            CONTAINER_MAGIC, magic
        ));
    }

    let header_len = read_u32_le(data, &mut cursor)? as usize;
    let header_bytes = read_slice(data, &mut cursor, header_len)?;
    let header: ContainerHeaderJson = serde_json::from_slice(header_bytes)
        .map_err(|e| format!("failed to parse ZFMLIB02 header JSON: {e}"))?;

    if header.schema != "zf-mod-banks/v2" {
        return Err(format!("unsupported ZFMLIB02 header schema: {}", header.schema));
    }
    if header.base_bank_id != BASE_BANK_ID {
        return Err(format!(
            "unexpected base_bank_id '{}', expected '{BASE_BANK_ID}'",
            header.base_bank_id
        ));
    }
    if header.w2_site_va != W2_SITE_VA
        || header.w2_stock_end != W2_STOCK_END
        || header.w2_limit != W2_LIMIT
    {
        return Err("ZFMLIB02 W2 constants do not match Nikon Zf C 3.01".to_string());
    }
    let mut glue_bits: Vec<u8> = header.banks.iter().filter_map(|b| b.glue_bit).collect();
    glue_bits.sort_unstable();
    let num_glue_banks = glue_bits.len();
    if num_glue_banks > 8 {
        return Err(format!(
            "ZFMLIB02 supports at most 8 glue banks (u8 mask), got {num_glue_banks}"
        ));
    }
    let expected_bits: Vec<u8> = (0..num_glue_banks as u8).collect();
    if glue_bits != expected_bits {
        return Err(format!(
            "ZFMLIB02 glue_bit assignments must be contiguous 0..{num_glue_banks}, got {glue_bits:?}"
        ));
    }
    let expected_glue_count = 1usize << num_glue_banks;
    if header.glue_w2_max.len() != expected_glue_count
        || header.glue_records.len() != expected_glue_count
        || header.glue_bytes.len() != expected_glue_count
        || header.glue_sha256.len() != expected_glue_count
    {
        return Err(format!(
            "ZFMLIB02 glue tables must have {expected_glue_count} entries (masks 00..{:02}), got {}",
            expected_glue_count - 1,
            header.glue_w2_max.len()
        ));
    }

    let entry_count = read_u32_le(data, &mut cursor)? as usize;
    let mut entries = Vec::with_capacity(entry_count);
    let mut entry_by_name = HashMap::with_capacity(entry_count);

    for i in 0..entry_count {
        let name_len = read_u16_le(data, &mut cursor)? as usize;
        let name_bytes = read_slice(data, &mut cursor, name_len)?;
        let name = std::str::from_utf8(name_bytes)
            .map_err(|e| format!("invalid UTF-8 entry name at index {i}: {e}"))?
            .to_string();
        let raw_len = read_u32_le(data, &mut cursor)? as usize;
        let sha_slice = read_slice(data, &mut cursor, 32)?;
        let mut raw_sha256 = [0u8; 32];
        raw_sha256.copy_from_slice(sha_slice);
        let comp_len = read_u32_le(data, &mut cursor)? as usize;
        let comp_offset = cursor;
        let _ = read_slice(data, &mut cursor, comp_len)?;
        if entry_by_name.insert(name.clone(), i).is_some() {
            return Err(format!("duplicate entry {name} in ZFMLIB02 container"));
        }
        entries.push(ContainerEntryMeta {
            name,
            raw_len,
            raw_sha256,
            comp_offset,
            comp_len,
        });
    }

    if cursor != data.len() {
        return Err(format!(
            "trailing {} unexpected bytes at end of ZFMLIB02 container",
            data.len() - cursor
        ));
    }

    // Decompress & SHA-256 verify library.json immediately on first load (<1 ms).
    let index_entry_idx = *entry_by_name
        .get("library.json")
        .ok_or_else(|| "missing library.json in ZFMLIB02 container".to_string())?;
    let index_raw = decompress_entry(&entries[index_entry_idx]).map_err(|e| e.to_string())?;
    let actual_index_sha = sha256_hex(&index_raw);
    if actual_index_sha != header.index_sha256 {
        return Err(format!(
            "library.json SHA-256 mismatch: header has {}, actual is {}",
            header.index_sha256, actual_index_sha
        ));
    }
    let index: LibraryIndexJson = serde_json::from_slice(&index_raw)
        .map_err(|e| format!("failed to parse library.json: {e}"))?;
    if index.schema != "zf-mod-library/v2" {
        return Err(format!("unsupported library.json schema: {}", index.schema));
    }
    if index.stock_package_sha256 != STOCK_PACKAGE_SHA256
        || index.stock_eg_sha256 != STOCK_EG_SHA256
    {
        return Err("library.json stock anchors do not match Nikon Zf C 3.01 constants".to_string());
    }

    // Validate bank entries, glue entries, and AF .zbin entries exist in container directory.
    let mut bank_index_by_id = HashMap::with_capacity(header.banks.len());
    let mut feature_to_bank: HashMap<String, String> = HashMap::with_capacity(index.features.len());
    let mut bank_descriptors = Vec::with_capacity(header.banks.len());
    for (idx, b) in header.banks.iter().enumerate() {
        if !b.uses_af_slots {
            let entry_name = format!("banks/{}.json", b.id);
            if !entry_by_name.contains_key(&entry_name) {
                return Err(format!("missing embedded bank payload {entry_name}"));
            }
        }
        if bank_index_by_id.insert(b.id.clone(), idx).is_some() {
            return Err(format!("duplicate bank id '{}'", b.id));
        }
        for f in &b.features {
            if feature_to_bank.insert(f.id.clone(), b.id.clone()).is_some() {
                return Err(format!("duplicate feature '{}' across banks", f.id));
            }
        }
        bank_descriptors.push(FeatureBankDescriptor {
            id: b.id.clone(),
            name: b.name.clone(),
            tagline: b.tagline.clone(),
            description: b.description.clone(),
            required: b.required,
            glue_bit: b.glue_bit,
            is_pure_additive: b.is_pure_additive,
            w2_max: b.w2_max,
            invariant_records: b.invariant_records,
            invariant_bytes: b.invariant_bytes,
            features: b.features.clone(),
            antirequisite_modules: b.antirequisite_modules.clone(),
        });
    }
    if !bank_index_by_id.contains_key(BASE_BANK_ID) {
        return Err(format!("missing mandatory base bank '{BASE_BANK_ID}'"));
    }
    for m in 0..expected_glue_count {
        let gname = format!("glue/mask_{m:02}.json");
        if !entry_by_name.contains_key(&gname) {
            return Err(format!("missing embedded glue payload {gname}"));
        }
    }

    let mut af_slot_index_by_id = HashMap::with_capacity(header.af_slots.len());
    let mut af_slot_descriptors = Vec::with_capacity(header.af_slots.len());
    for (idx, s) in header.af_slots.iter().enumerate() {
        if af_slot_index_by_id.insert(s.id.clone(), idx).is_some() {
            return Err(format!("duplicate AF slot id '{}'", s.id));
        }
        let mut variants = Vec::with_capacity(s.variants.len());
        for v in &s.variants {
            if !v.is_stock {
                let zname = format!("af/{}/{}.zbin", s.id, v.id);
                if !entry_by_name.contains_key(&zname) {
                    return Err(format!("missing embedded AF binary entry {zname}"));
                }
            }
            variants.push(AfVariantInfo {
                id: v.id.clone(),
                label: v.label.clone(),
                filename: v.filename.clone(),
                role: v.role.clone(),
                best_for: v.best_for.clone(),
                strengths: v.strengths.clone(),
                tradeoffs: v.tradeoffs.clone(),
                latency_delta: v.latency_delta.clone(),
                source_author: v.source_author.clone(),
                source_repo: v.source_repo.clone(),
                is_default: v.is_default,
                is_stock: v.is_stock,
                file_sha256: v.file_sha256.clone(),
                bytes_patched: v.bytes_patched,
            });
        }
        af_slot_descriptors.push(AfSlotDescriptor {
            id: s.id.clone(),
            name: s.name.clone(),
            engine: s.engine.clone(),
            input_size: s.input_size.clone(),
            nor_va: s.nor_va,
            default_variant: s.default_variant.clone(),
            variants,
        });
    }

    let mut feature_descriptors = Vec::with_capacity(index.features.len());
    for f in &index.features {
        let bank_id = feature_to_bank
            .get(&f.id)
            .ok_or_else(|| format!("feature '{}' is not assigned to any bank", f.id))?
            .clone();
        let (category, summary) = feature_metadata(&f.id, &f.title);
        feature_descriptors.push(FeatureDescriptor {
            id: f.id.clone(),
            title: f.title.clone(),
            bank_id,
            category,
            records: f.records,
            bytes: f.bytes,
            sha256: f.sha256.clone(),
            summary,
        });
    }

    let official_versions: BTreeMap<String, OfficialVersionHashes> = index
        .versions
        .iter()
        .map(|(ver, info)| {
            (
                ver.clone(),
                OfficialVersionHashes {
                    package_sha256: info.package_sha256.clone(),
                    eg_sha256: info.eg_sha256.clone(),
                },
            )
        })
        .collect();
    if official_versions != header.versions {
        return Err("header version hashes do not match library.json".to_string());
    }

    let info = EmbeddedLibraryInfo {
        tag: header.tag.clone(),
        base_bank_id: header.base_bank_id.clone(),
        index_sha256: header.index_sha256.clone(),
        stock_package_sha256: header.stock_package_sha256.clone(),
        stock_eg_sha256: header.stock_eg_sha256.clone(),
        official_versions,
        banks: bank_descriptors,
        af_slots: af_slot_descriptors,
        features: feature_descriptors,
        antirequisite_modules: header.antirequisite_modules.clone(),
        release_hashes_text: header.release_hashes_text.clone(),
    };

    Ok(LoadedContainer {
        header,
        index,
        entries,
        entry_by_name,
        bank_index_by_id,
        af_slot_index_by_id,
        info,
    })
}

fn load_and_verify_bank(
    lib: &LoadedContainer,
    bank_id: &str,
) -> Result<(BankPayloadJson, String), RepackError> {
    let bidx = *lib
        .bank_index_by_id
        .get(bank_id)
        .ok_or_else(|| RepackError::ModSelection(format!("unknown bank id '{bank_id}'")))?;
    let meta = &lib.header.banks[bidx];
    if meta.uses_af_slots {
        return Err(RepackError::ModLibrary(format!(
            "bank '{bank_id}' is backed by AF slots, not a JSON bank entry"
        )));
    }
    let entry_name = format!("banks/{bank_id}.json");
    let eidx = *lib
        .entry_by_name
        .get(&entry_name)
        .ok_or_else(|| RepackError::ModLibrary(format!("missing container entry {entry_name}")))?;
    let raw = decompress_entry(&lib.entries[eidx])?;
    let actual_sha = sha256_hex(&raw);
    if actual_sha != meta.sha256 {
        return Err(RepackError::ModLibrary(format!(
            "bank {bank_id} SHA-256 mismatch: expected {}, got {actual_sha}",
            meta.sha256
        )));
    }
    let payload: BankPayloadJson = serde_json::from_slice(&raw)
        .map_err(|e| RepackError::ModLibrary(format!("failed to parse {entry_name} JSON: {e}")))?;
    if payload.id != meta.id
        || payload.required != meta.required
        || payload.glue_bit != meta.glue_bit
        || payload.w2_max != meta.w2_max
        || payload.records.len() != meta.invariant_records
    {
        return Err(RepackError::ModLibrary(format!(
            "bank {bank_id} metadata mismatch against ZFMLIB02 header"
        )));
    }
    Ok((payload, actual_sha))
}

fn load_and_verify_glue(
    lib: &LoadedContainer,
    mask: u8,
) -> Result<(GluePayloadJson, String), RepackError> {
    let m = mask as usize;
    if m >= lib.header.glue_sha256.len() {
        return Err(RepackError::ModLibrary(format!("invalid glue mask {mask}")));
    }
    let entry_name = format!("glue/mask_{mask:02}.json");
    let eidx = *lib
        .entry_by_name
        .get(&entry_name)
        .ok_or_else(|| RepackError::ModLibrary(format!("missing container entry {entry_name}")))?;
    let raw = decompress_entry(&lib.entries[eidx])?;
    let actual_sha = sha256_hex(&raw);
    if actual_sha != lib.header.glue_sha256[m] {
        return Err(RepackError::ModLibrary(format!(
            "{entry_name} SHA-256 mismatch: expected {}, got {actual_sha}",
            lib.header.glue_sha256[m]
        )));
    }
    let payload: GluePayloadJson = serde_json::from_slice(&raw)
        .map_err(|e| RepackError::ModLibrary(format!("failed to parse {entry_name} JSON: {e}")))?;
    if payload.mask != mask
        || payload.w2_max != lib.header.glue_w2_max[m]
        || payload.records.len() != lib.header.glue_records[m]
    {
        return Err(RepackError::ModLibrary(format!(
            "{entry_name} metadata mismatch against ZFMLIB02 header"
        )));
    }
    Ok((payload, actual_sha))
}

pub(crate) fn load_and_verify_af_variant(
    lib: &LoadedContainer,
    slot_id: &str,
    variant_id: &str,
) -> Result<(Vec<AfBinaryRecord>, String), RepackError> {
    let sidx = *lib
        .af_slot_index_by_id
        .get(slot_id)
        .ok_or_else(|| RepackError::ModSelection(format!("unknown AF slot '{slot_id}'")))?;
    let slot_meta = &lib.header.af_slots[sidx];
    let var_meta = slot_meta
        .variants
        .iter()
        .find(|v| v.id == variant_id)
        .ok_or_else(|| {
            let valid: Vec<&str> = slot_meta.variants.iter().map(|v| v.id.as_str()).collect();
            RepackError::ModSelection(format!(
                "unknown AF variant '{variant_id}' for slot '{slot_id}' (valid: {})",
                valid.join(", ")
            ))
        })?;
    if var_meta.is_stock {
        return Ok((Vec::new(), String::new()));
    }

    let entry_name = format!("af/{slot_id}/{variant_id}.zbin");
    let eidx = *lib
        .entry_by_name
        .get(&entry_name)
        .ok_or_else(|| RepackError::ModLibrary(format!("missing container entry {entry_name}")))?;
    let raw = decompress_entry(&lib.entries[eidx])?;
    let actual_sha = sha256_hex(&raw);
    if actual_sha != var_meta.zbin_sha256 {
        return Err(RepackError::ModLibrary(format!(
            "{entry_name} SHA-256 mismatch: expected {}, got {actual_sha}",
            var_meta.zbin_sha256
        )));
    }

    let mut cursor = 0usize;
    let count = read_u32_le(&raw, &mut cursor).map_err(RepackError::ModLibrary)? as usize;
    if count != var_meta.records {
        return Err(RepackError::ModLibrary(format!(
            "{entry_name} record count mismatch: expected {}, got {count}",
            var_meta.records
        )));
    }
    let mut records = Vec::with_capacity(count);
    let mut total_bytes = 0usize;
    for _ in 0..count {
        let va = read_u64_le(&raw, &mut cursor).map_err(RepackError::ModLibrary)?;
        let len = read_u32_le(&raw, &mut cursor).map_err(RepackError::ModLibrary)? as usize;
        let pre = read_slice(&raw, &mut cursor, 8).map_err(RepackError::ModLibrary)?;
        let mut preimage_sha8 = [0u8; 8];
        preimage_sha8.copy_from_slice(pre);
        let xor_slice = read_slice(&raw, &mut cursor, len).map_err(RepackError::ModLibrary)?;
        total_bytes += len;
        records.push(AfBinaryRecord {
            va,
            preimage_sha8,
            xor_bytes: xor_slice.to_vec(),
        });
    }
    if cursor != raw.len() {
        return Err(RepackError::ModLibrary(format!(
            "{entry_name}: trailing {} bytes",
            raw.len() - cursor
        )));
    }
    if total_bytes != var_meta.bytes_patched {
        return Err(RepackError::ModLibrary(format!(
            "{entry_name} patched byte count mismatch: expected {}, got {total_bytes}",
            var_meta.bytes_patched
        )));
    }
    Ok((records, actual_sha))
}

/// Validate that every slot and variant in `af_selection` exists in the embedded `ZFMLIB02` library.
pub fn validate_af_selection(sel: &AfModelSelection) -> Result<(), RepackError> {
    let lib = container()?;
    for (slot_id, var_id) in &sel.slots {
        let sidx = *lib.af_slot_index_by_id.get(slot_id).ok_or_else(|| {
            let valid: Vec<&str> = lib.info.af_slots.iter().map(|s| s.id.as_str()).collect();
            RepackError::ModSelection(format!(
                "unknown AF slot '{slot_id}' (valid slots: {})",
                valid.join(", ")
            ))
        })?;
        let slot_meta = &lib.header.af_slots[sidx];
        if !slot_meta.variants.iter().any(|v| v.id == *var_id) {
            let valid: Vec<&str> = slot_meta.variants.iter().map(|v| v.id.as_str()).collect();
            return Err(RepackError::ModSelection(format!(
                "unknown AF variant '{var_id}' for slot '{slot_id}' (valid: {})",
                valid.join(", ")
            )));
        }
    }
    Ok(())
}

// =============================================================================
// Public Addressing, W2 Endpoint Encoding, Inspection & Bank Resolution
// =============================================================================

/// Convert a Nikon Zf C 3.01 virtual address (`VA`) to a byte offset inside `eg2110`.
///
/// Mirrors `zflib.py::off`:
/// - `va < 0xA0000000` -> `va - 0x40160000`
/// - `va >= 0xA0000000` -> `va - 0x9FE091000`
pub fn va_to_eg_offset(va: u64) -> Result<usize, RepackError> {
    let off = if va < DATA_THRESHOLD {
        va.checked_sub(CODE_BASE)
    } else {
        va.checked_sub(DATA_DELTA)
    }
    .ok_or_else(|| RepackError::ModLibrary(format!("VA 0x{va:X} underflows EG segment base")))?;
    usize::try_from(off)
        .map_err(|_| RepackError::ModLibrary(format!("VA 0x{va:X} offset overflows usize")))
}

fn parse_va_hex(va_hex: &str) -> Result<u64, RepackError> {
    let trimmed = va_hex
        .trim()
        .strip_prefix("0x")
        .or_else(|| va_hex.trim().strip_prefix("0X"))
        .unwrap_or(va_hex.trim());
    u64::from_str_radix(trimmed, 16)
        .map_err(|e| RepackError::ModLibrary(format!("invalid VA hex '{va_hex}': {e}")))
}

/// Encode the 8-byte AArch64 W2 boot-copy endpoint sequence at `0x41147D80`, matching `f32.py::_endpoint`:
/// - `movz x8, #(end & 0xffff)`
/// - `movk x8, #(end >> 16), lsl #16`
pub fn encode_w2_endpoint(end: u64) -> Result<[u8; 8], RepackError> {
    if !(W2_STOCK_END..=W2_LIMIT).contains(&end) || (end & 3) != 0 {
        return Err(RepackError::ModLibrary(format!(
            "invalid W2 endpoint 0x{end:X} (must be 4-byte aligned in 0x{W2_STOCK_END:X}..=0x{W2_LIMIT:X})"
        )));
    }
    let lo16 = (end & 0xFFFF) as u32;
    let hi16 = ((end >> 16) & 0xFFFF) as u32;
    let insn0 = 0xD280_0008u32 | (lo16 << 5);
    let insn1 = 0xF2A0_0008u32 | (hi16 << 5);
    let mut out = [0u8; 8];
    out[..4].copy_from_slice(&insn0.to_le_bytes());
    out[4..8].copy_from_slice(&insn1.to_le_bytes());
    Ok(out)
}

fn align_w2_end(raw_max: u64) -> u64 {
    if raw_max > W2_STOCK_END {
        (raw_max + 3) & !3
    } else {
        W2_STOCK_END
    }
}

/// Return metadata, bank descriptors, AF slot/variant descriptors, and feature descriptors (<2 ms).
pub fn embedded_library_info() -> Result<EmbeddedLibraryInfo, RepackError> {
    let mut info = container()?.info.clone();
    info.official_versions
        .retain(|ver, _| crate::eg::validate_updatable_c301_version(ver).is_ok());
    Ok(info)
}

/// Return all bank IDs in canonical order (base + all selectable banks).
pub fn all_bank_ids() -> Result<Vec<String>, RepackError> {
    Ok(container()?.info.banks.iter().map(|b| b.id.clone()).collect())
}

/// Return the optional selectable bank IDs in canonical order (excluding mandatory `base-essentials`).
pub fn selectable_bank_ids() -> Result<Vec<String>, RepackError> {
    Ok(container()?
        .info
        .banks
        .iter()
        .filter(|b| !b.required)
        .map(|b| b.id.clone())
        .collect())
}

/// Resolve any subset of selectable banks on top of the mandatory `base-essentials` base.
///
/// - Passing `&[]` or `&["base-essentials"]` resolves to the **Minimum Mod** (`glue_mask = 0`).
/// - Accepts bank IDs in any order, deduplicates, orders canonically, computes `glue_mask`
///   and dynamic `effective_w2_end`, and collects anti-requisite SD card module warnings.
pub fn resolve_bank_selection(bank_ids: &[String]) -> Result<ResolvedBankSelection, RepackError> {
    let lib = container()?;
    let mut chosen_set: HashSet<String> = HashSet::new();
    chosen_set.insert(lib.header.base_bank_id.clone());

    for raw in bank_ids {
        let id = raw.trim();
        if id.is_empty() {
            continue;
        }
        if !lib.bank_index_by_id.contains_key(id) {
            let valid: Vec<&str> = lib.info.banks.iter().map(|b| b.id.as_str()).collect();
            return Err(RepackError::ModSelection(format!(
                "unknown bank '{id}' (valid banks: {})",
                valid.join(", ")
            )));
        }
        chosen_set.insert(id.to_string());
    }

    let mut selected_banks = Vec::with_capacity(chosen_set.len());
    let mut selected_optional_banks = Vec::new();
    let mut glue_mask: u8 = 0;
    let mut raw_w2 = lib.header.w2_stock_end;
    let mut total_records = 0usize;
    let mut total_changed_bytes = 0usize;
    let mut active_features: HashSet<String> = HashSet::new();

    for bank in &lib.info.banks {
        if chosen_set.contains(&bank.id) {
            selected_banks.push(bank.id.clone());
            if !bank.required {
                selected_optional_banks.push(bank.id.clone());
            }
            total_records += bank.invariant_records;
            total_changed_bytes += bank.invariant_bytes;
            if let Some(bit) = bank.glue_bit {
                glue_mask |= 1u8 << bit;
            } else if !bank.required {
                raw_w2 = raw_w2.max(bank.w2_max);
            }
            for f in &bank.features {
                active_features.insert(f.id.clone());
            }
        }
    }

    let gm = glue_mask as usize;
    raw_w2 = raw_w2.max(lib.header.glue_w2_max[gm]);
    total_records += lib.header.glue_records[gm];
    total_changed_bytes += lib.header.glue_bytes[gm];

    let effective_w2_end = align_w2_end(raw_w2);
    let needs_w2_patch = effective_w2_end > lib.header.w2_stock_end;
    if needs_w2_patch {
        total_records += 1;
        total_changed_bytes += 8;
    }

    let resolved_features: Vec<String> = lib
        .info
        .features
        .iter()
        .filter(|f| active_features.contains(&f.id))
        .map(|f| f.id.clone())
        .collect();

    let all_banks_selected = selected_banks.len() == lib.info.banks.len();
    let is_minimum_mod = selected_optional_banks.is_empty();

    let mut antirequisite_warnings = Vec::new();
    for (wlm, fid) in &lib.header.antirequisite_modules {
        if active_features.contains(fid) {
            antirequisite_warnings.push(format!(
                "Remove {wlm} from SD card (duplicates built-in feature {fid})"
            ));
        }
    }

    Ok(ResolvedBankSelection {
        selected_banks,
        selected_optional_banks,
        all_banks_selected,
        is_minimum_mod,
        glue_mask,
        effective_w2_end,
        needs_w2_patch,
        total_features: resolved_features.len(),
        resolved_features,
        total_records,
        total_changed_bytes,
        antirequisite_warnings,
        official_hash_applicable: all_banks_selected,
        wifi_region: None,
    })
}

/// Decompress and SHA-256 verify `library.json`, all JSON banks, all glue masks (`00..2^G-1`),
/// all 15 binary AF model variants across 7 NOR slots, and prove **zero byte overlaps across ALL
/// `2^N` bank combinations AND all 16 AF model variants (+ dynamic W2)** in Rust.
pub fn verify_embedded_library() -> Result<Vec<VerificationStep>, RepackError> {
    let lib = container()?;
    let glue_count = lib.header.glue_w2_max.len();
    let mut steps = Vec::with_capacity(lib.header.banks.len() + glue_count + 20);
    let mut step_no: u8 = 1;

    // 1. library.json
    let idx_entry = &lib.entries[*lib.entry_by_name.get("library.json").unwrap()];
    let idx_raw = decompress_entry(idx_entry)?;
    let idx_sha = sha256_hex(&idx_raw);
    if idx_sha != lib.header.index_sha256 {
        return Err(RepackError::ModLibrary(format!(
            "library.json SHA-256 mismatch: expected {}, got {idx_sha}",
            lib.header.index_sha256
        )));
    }
    steps.push(VerificationStep {
        step: step_no,
        name: "library.json".to_string(),
        passed: true,
        detail: format!(
            "ZFMLIB02 {} verified ({} banks, {} features, {} AF slots)",
            RELEASE,
            lib.info.banks.len(),
            lib.info.features.len(),
            lib.info.af_slots.len()
        ),
        sha256: Some(idx_sha),
    });
    step_no += 1;

    // 2. Non-AF JSON banks
    let mut bank_spans: HashMap<String, Vec<(usize, usize)>> = HashMap::new();
    for b in &lib.header.banks {
        if b.uses_af_slots {
            continue;
        }
        let (payload, sha) = load_and_verify_bank(lib, &b.id)?;
        let mut spans = Vec::with_capacity(payload.records.len());
        let mut total_bytes = 0usize;
        for (va_hex, sz, _old_sha, mask_hex) in &payload.records {
            if *sz == 0 || mask_hex.len() != *sz * 2 {
                return Err(RepackError::ModLibrary(format!(
                    "bank {} invalid mask length at {va_hex}",
                    b.id
                )));
            }
            let off = va_to_eg_offset(parse_va_hex(va_hex)?)?;
            if off + *sz > EG_PAYLOAD_SIZE {
                return Err(RepackError::ModLibrary(format!(
                    "bank {} out of EG bounds at {va_hex}",
                    b.id
                )));
            }
            spans.push((off, off + *sz));
            total_bytes += *sz;
        }
        check_spans_disjoint(&mut spans, &format!("bank:{}", b.id))?;
        bank_spans.insert(b.id.clone(), spans);
        let role = if b.required {
            "required base".to_string()
        } else if let Some(bit) = b.glue_bit {
            format!("glue bit {bit}")
        } else {
            "pure additive".to_string()
        };
        steps.push(VerificationStep {
            step: step_no,
            name: format!("bank/{}", b.id),
            passed: true,
            detail: format!(
                "{role}, {} invariant recs, {total_bytes} B, w2_max=0x{:X}",
                payload.records.len(),
                payload.w2_max
            ),
            sha256: Some(sha),
        });
        step_no += 1;
    }

    // 3. All glue masks (00..glue_count-1)
    let mut glue_spans: Vec<Vec<(usize, usize)>> = Vec::with_capacity(glue_count);
    for m_idx in 0..glue_count {
        let m = m_idx as u8;
        let (payload, sha) = load_and_verify_glue(lib, m)?;
        let mut spans = Vec::with_capacity(payload.records.len());
        let mut total_bytes = 0usize;
        for (va_hex, sz, _old_sha, mask_hex) in &payload.records {
            if *sz == 0 || mask_hex.len() != *sz * 2 {
                return Err(RepackError::ModLibrary(format!(
                    "glue mask {m:02} invalid mask length at {va_hex}"
                )));
            }
            let off = va_to_eg_offset(parse_va_hex(va_hex)?)?;
            if off + *sz > EG_PAYLOAD_SIZE {
                return Err(RepackError::ModLibrary(format!(
                    "glue mask {m:02} out of EG bounds at {va_hex}"
                )));
            }
            spans.push((off, off + *sz));
            total_bytes += *sz;
        }
        check_spans_disjoint(&mut spans, &format!("glue:mask_{m:02}"))?;
        glue_spans.push(spans);
        steps.push(VerificationStep {
            step: step_no,
            name: format!("glue/mask_{m:02}"),
            passed: true,
            detail: format!(
                "{} mask-dependent recs, {total_bytes} B, w2_max=0x{:X}",
                payload.records.len(),
                payload.w2_max
            ),
            sha256: Some(sha),
        });
        step_no += 1;
    }

    // 4. All 15 binary AF model variants across all 7 NOR slots
    let mut af_default_spans: Vec<(usize, usize)> = Vec::new();
    let mut af_all_variant_spans: Vec<(String, Vec<(usize, usize)>)> = Vec::new();
    let mut total_af_variants = 0usize;
    for slot in &lib.header.af_slots {
        for var in &slot.variants {
            if var.is_stock {
                continue;
            }
            let (recs, sha) = load_and_verify_af_variant(lib, &slot.id, &var.id)?;
            let mut spans = Vec::with_capacity(recs.len());
            for r in &recs {
                let off = va_to_eg_offset(r.va)?;
                let end = off + r.xor_bytes.len();
                if end > EG_PAYLOAD_SIZE {
                    return Err(RepackError::ModLibrary(format!(
                        "af/{}/{} out of EG bounds at 0x{:X}",
                        slot.id, var.id, r.va
                    )));
                }
                spans.push((off, end));
            }
            check_spans_disjoint(&mut spans, &format!("af:{}/{}", slot.id, var.id))?;
            if var.is_default {
                af_default_spans.extend_from_slice(&spans);
            }
            af_all_variant_spans.push((format!("{}/{}", slot.id, var.id), spans));
            total_af_variants += 1;
            steps.push(VerificationStep {
                step: step_no,
                name: format!("af/{}/{}", slot.id, var.id),
                passed: true,
                detail: format!(
                    "{} rec, {} B ({})",
                    recs.len(),
                    var.bytes_patched,
                    if var.is_default { "default" } else { "variant" }
                ),
                sha256: Some(sha),
            });
            step_no += 1;
        }
    }
    check_spans_disjoint(&mut af_default_spans, "af-default-7-slots")?;
    bank_spans.insert(AF_BANK_ID.to_string(), af_default_spans);

    // 5. Exhaustive 2^N-combination orthogonality proof + all AF variants disjointness!
    let selectable: Vec<String> = lib
        .info
        .banks
        .iter()
        .filter(|b| !b.required)
        .map(|b| b.id.clone())
        .collect();
    let selectable_count = selectable.len();
    if selectable_count == 0 || selectable_count > 12 {
        return Err(RepackError::ModLibrary(format!(
            "unsupported selectable bank count: {selectable_count}"
        )));
    }
    let total_combos = 1usize << selectable_count;
    let w2_off = va_to_eg_offset(lib.header.w2_site_va)?;
    for combo in 0..total_combos {
        let chosen: Vec<String> = selectable
            .iter()
            .enumerate()
            .filter(|(i, _)| (combo & (1usize << i)) != 0)
            .map(|(_, id)| id.clone())
            .collect();
        let resolved = resolve_bank_selection(&chosen)?;
        let mut spans: Vec<(usize, usize)> = Vec::with_capacity(resolved.total_records);
        for bid in &resolved.selected_banks {
            spans.extend_from_slice(&bank_spans[bid]);
        }
        spans.extend_from_slice(&glue_spans[resolved.glue_mask as usize]);
        if resolved.needs_w2_patch {
            spans.push((w2_off, w2_off + 8));
        }
        check_spans_disjoint(&mut spans, &format!("combo#{combo:03}({:?})", resolved.selected_banks))?;
    }

    // Check every individual AF variant against all non-AF banks + full glue mask + W2!
    let mut full_non_af: Vec<(usize, usize)> = Vec::new();
    for b in &lib.header.banks {
        if !b.uses_af_slots {
            full_non_af.extend_from_slice(&bank_spans[&b.id]);
        }
    }
    full_non_af.extend_from_slice(&glue_spans[glue_count - 1]);
    full_non_af.push((w2_off, w2_off + 8));
    for (label, vspans) in &af_all_variant_spans {
        let mut combined = full_non_af.clone();
        combined.extend_from_slice(vspans);
        check_spans_disjoint(&mut combined, &format!("full+af:{label}"))?;
    }

    steps.push(VerificationStep {
        step: step_no,
        name: format!("{total_combos}-combo + {total_af_variants}-AF orthogonality"),
        passed: true,
        detail: format!(
            "Verified 0 byte overlaps across all {total_combos}/{total_combos} bank combinations AND all {total_af_variants} AF model variants (+ dynamic W2)."
        ),
        sha256: None,
    });
    step_no += 1;

    // 6. Summary
    steps.push(VerificationStep {
        step: step_no,
        name: "Embedded ZFMLIB02 summary".to_string(),
        passed: true,
        detail: format!(
            "{} verified: 1 required base + {selectable_count} selectable banks ({total_combos} combos), {glue_count} glue masks, {} AF slots ({total_af_variants} variants), {} B container.",
            RELEASE,
            lib.info.af_slots.len(),
            EMBEDDED_LIBRARY_ZFM.len()
        ),
        sha256: Some(sha256_hex(EMBEDDED_LIBRARY_ZFM)),
    });

    Ok(steps)
}

// =============================================================================
// Low-Level Helpers
// =============================================================================

fn check_spans_disjoint(spans: &mut [(usize, usize)], label: &str) -> Result<(), RepackError> {
    spans.sort_unstable();
    for pair in spans.windows(2) {
        if pair[0].1 > pair[1].0 {
            return Err(RepackError::VerificationFailed(format!(
                "overlapping patch spans in {label}: 0x{:X}..0x{:X} vs 0x{:X}..0x{:X}",
                pair[0].0, pair[0].1, pair[1].0, pair[1].1
            )));
        }
    }
    Ok(())
}

fn apply_xor_mask_into(
    stock: &[u8],
    out: &mut [u8],
    start: usize,
    mask_hex: &str,
    expected_size: usize,
) -> Result<(), RepackError> {
    if expected_size == 0 || mask_hex.len() != expected_size * 2 {
        return Err(RepackError::ModLibrary(format!(
            "invalid XOR mask length at 0x{start:X}: expected {} hex chars, got {}",
            expected_size * 2,
            mask_hex.len()
        )));
    }
    let end = start.checked_add(expected_size).ok_or_else(|| {
        RepackError::ModLibrary(format!("patch extent overflow at 0x{start:X}"))
    })?;
    if end > stock.len() || end > out.len() {
        return Err(RepackError::ModLibrary(format!(
            "patch extent 0x{start:X}..0x{end:X} exceeds buffer size {}",
            stock.len()
        )));
    }
    let mask = hex::decode(mask_hex)
        .map_err(|e| RepackError::ModLibrary(format!("invalid hex mask at 0x{start:X}: {e}")))?;
    for (i, &m) in mask.iter().enumerate() {
        out[start + i] = stock[start + i] ^ m;
    }
    Ok(())
}

/// Records with complete masks: every copied piece is read from the user's own firmware.
fn with_copies(
    stock_eg: &[u8],
    mut records: Vec<XorRecord>,
    copies: &[StockCopy],
) -> Result<Vec<XorRecord>, RepackError> {
    for &(record, at, from, len) in copies {
        let bad = || RepackError::ModLibrary(format!("invalid copy in record {record}"));
        let (va_hex, size, _, mask_hex) = records.get_mut(record).ok_or_else(bad)?;
        let to = va_to_eg_offset(parse_va_hex(va_hex)?)? + at;
        if at + len > *size || from + len > EG_PAYLOAD_SIZE || to + len > EG_PAYLOAD_SIZE {
            return Err(bad());
        }
        let mask: Vec<u8> = stock_eg[to..to + len]
            .iter()
            .zip(&stock_eg[from..from + len])
            .map(|(old, new)| old ^ new)
            .collect();
        mask_hex.replace_range(at * 2..(at + len) * 2, &hex::encode(mask));
    }
    Ok(records)
}

fn mark_bitmap_range(
    bits: &mut [u8],
    start: usize,
    end: usize,
    label: &str,
) -> Result<(), RepackError> {
    for pos in start..end {
        let byte_idx = pos >> 3;
        let mask = 1u8 << (pos & 7);
        if (bits[byte_idx] & mask) != 0 {
            return Err(RepackError::VerificationFailed(format!(
                "{label}: byte at EG offset 0x{pos:X} overlaps another record"
            )));
        }
        bits[byte_idx] |= mask;
    }
    Ok(())
}

#[inline]
fn bitmap_is_set(bits: &[u8], pos: usize) -> bool {
    (bits[pos >> 3] & (1u8 << (pos & 7))) != 0
}

/// What the last look at a finished build found.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct BuildCheck {
    /// Separate places that the mods change.
    pub places: usize,
    /// Places where Nikon's code now jumps into a mod or to other code.
    pub hooks: usize,
}

/// Nikon's code ends before this offset; AF models, tables and pictures follow.
const CODE_END: usize = 0x41D0_0000 - 0x4016_0000;

/// Is the build ready? Everything around the changed places must still be Nikon's original, and no
/// hook may lead to an empty area, for example because the code it needs was not selected.
fn check_build(stock: &[u8], built: &[u8], owned: &[u8]) -> Result<BuildCheck, RepackError> {
    let mut check = BuildCheck::default();
    let mut inside = false;
    for at in 0..EG_PAYLOAD_SIZE {
        let changed = bitmap_is_set(owned, at);
        check.places += usize::from(changed && !inside);
        inside = changed;
        if !changed && stock[at] != built[at] {
            return Err(RepackError::VerificationFailed(format!(
                "not ready to build: EG offset 0x{at:X} beside a mod was changed"
            )));
        }
    }
    let word = |data: &[u8], at: usize| u32::from_le_bytes(data[at..at + 4].try_into().unwrap());
    let empty = |word: u32| word == 0 || word == u32::MAX;
    for at in (0..CODE_END).step_by(4) {
        let (old, new) = (word(stock, at), word(built, at));
        // AArch64 `b` and `bl`
        if old == new || empty(old) || (new >> 26) & 0x1F != 5 {
            continue;
        }
        let target = at as i64 + i64::from((new << 6) as i32 >> 6) * 4;
        let leads_to_code = usize::try_from(target)
            .is_ok_and(|t| t + 4 <= EG_PAYLOAD_SIZE && !empty(word(built, t)));
        if !leads_to_code {
            return Err(RepackError::VerificationFailed(format!(
                "not ready to build: the hook at 0x{:X} leads to an empty area",
                at + 0x4016_0000
            )));
        }
        check.hooks += 1;
    }
    Ok(check)
}

fn sha256_prefix8(data: &[u8]) -> [u8; 8] {
    let mut h = Sha256::new();
    h.update(data);
    let d = h.finalize();
    let mut out = [0u8; 8];
    out.copy_from_slice(&d[..8]);
    out
}

fn read_and_verify_stock_package(stock_pkg_path: &Path) -> Result<(Vec<u8>, String), RepackError> {
    if !stock_pkg_path.is_file() {
        return Err(RepackError::NotAFile(stock_pkg_path.to_path_buf()));
    }
    let meta = fs::metadata(stock_pkg_path).map_err(|source| RepackError::Io {
        path: stock_pkg_path.to_path_buf(),
        source,
    })?;
    if meta.len() as usize != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "stock Z_f_0301.bin",
            expected: PACKAGE_SIZE,
            actual: meta.len() as usize,
        });
    }
    let stock_raw = fs::read(stock_pkg_path).map_err(|source| RepackError::Io {
        path: stock_pkg_path.to_path_buf(),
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
    let stock_sha = sha256_hex(&stock_raw);
    if stock_sha != STOCK_PACKAGE_SHA256 {
        return Err(RepackError::StockPackageShaMismatch {
            expected: STOCK_PACKAGE_SHA256.to_string(),
            actual: stock_sha,
        });
    }
    Ok((stock_raw, stock_sha))
}

fn read_candidate_package(cand_pkg_path: &Path) -> Result<(Vec<u8>, String), RepackError> {
    if !cand_pkg_path.is_file() {
        return Err(RepackError::NotAFile(cand_pkg_path.to_path_buf()));
    }
    let meta = fs::metadata(cand_pkg_path).map_err(|source| RepackError::Io {
        path: cand_pkg_path.to_path_buf(),
        source,
    })?;
    if meta.len() as usize != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "candidate Z_f_0301.bin",
            expected: PACKAGE_SIZE,
            actual: meta.len() as usize,
        });
    }
    let raw = fs::read(cand_pkg_path).map_err(|source| RepackError::Io {
        path: cand_pkg_path.to_path_buf(),
        source,
    })?;
    if raw.len() != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "candidate Z_f_0301.bin",
            expected: PACKAGE_SIZE,
            actual: raw.len(),
        });
    }
    let sha = sha256_hex(&raw);
    Ok((raw, sha))
}

/// Split a package into its header and its body, without a second copy of the body.
pub(crate) fn split_package(mut package: Vec<u8>) -> (Vec<u8>, Vec<u8>) {
    let header = package[..BODY_OFFSET].to_vec();
    package.drain(..BODY_OFFSET);
    (header, package)
}

/// Encode a body into a complete package, decode it again and compare it with the body by its hash.
/// The plain body is freed first, so only the package and one test copy exist at the same time.
pub(crate) fn seal_package(
    key: &LoadedKeyMaterial,
    stock_header: &[u8],
    body: Vec<u8>,
    body_sha256: &str,
) -> Result<Vec<u8>, RepackError> {
    let digest = key.body_digest(&body);
    let mut package = Vec::with_capacity(PACKAGE_SIZE);
    package.extend_from_slice(&stock_header[..HEADER_DIGEST_START]);
    package.extend_from_slice(&digest);
    package.extend_from_slice(&lcg_tail(&digest));
    package.extend_from_slice(&body);
    drop(body);
    if package.len() != PACKAGE_SIZE {
        return Err(RepackError::VerificationFailed(format!(
            "assembled package size {} != {PACKAGE_SIZE}",
            package.len()
        )));
    }
    key.transform_body_in_place(&mut package[BODY_OFFSET..])?;

    let mut test = package[BODY_OFFSET..].to_vec();
    key.transform_body_in_place(&mut test)?;
    if sha256_hex(&test) != body_sha256 {
        return Err(RepackError::VerificationFailed(
            "round-trip decoded body differs from plaintext body".to_string(),
        ));
    }
    let test_digest = key.body_digest(&test);
    if test_digest != package[HEADER_DIGEST_START..HEADER_DIGEST_END]
        || lcg_tail(&test_digest) != package[HEADER_TAIL_START..HEADER_TAIL_END]
    {
        return Err(RepackError::VerificationFailed(
            "round-trip header digest or LCG tail mismatch".to_string(),
        ));
    }
    Ok(package)
}

fn default_safety_notices() -> Vec<String> {
    vec![
        "PACKAGED_INTERNAL_INTEGRITY_ONLY: Internal firmware integrity checks passed, but Nikon vendor outer RSA signing is NOT applied.".to_string(),
        "Local packaging verification does NOT establish camera admission or flash safety. Keep a verified sappOS-zf 128 MiB NOR backup before flashing.".to_string(),
        "Disconnect any USB cable before opening Setup -> Firmware version on the Nikon Zf.".to_string(),
        crate::sd::SIDECAR_NOTICE.to_string(),
    ]
}

fn format_sha256sums(files: &[(&str, &str)]) -> String {
    let mut out = String::new();
    for (sha, name) in files {
        out.push_str(sha);
        out.push_str("  ");
        out.push_str(name);
        out.push('\n');
    }
    out
}

/// Apply bank invariants + glue[mask] + selected AF slots + dynamic W2 onto `stock_eg`.
fn apply_resolved_banks_to_eg(
    lib: &LoadedContainer,
    stock_eg: &[u8],
    resolved: &ResolvedBankSelection,
    af_selection: &AfModelSelection,
) -> Result<(Vec<u8>, Vec<u8>, usize, usize), RepackError> {
    let mut mod_eg = stock_eg.to_vec();
    let mut owned_bits = vec![0u8; EG_SIZE_WITH_CRC.div_ceil(8)];
    let mut total_records = 0usize;
    let mut total_bytes_patched = 0usize;
    let mut af_enabled = false;

    let mut apply_records =
        |source_label: &str, records: &[XorRecord]| -> Result<(), RepackError> {
            for (va_hex, len, old_sha16, mask_hex) in records {
                let o = va_to_eg_offset(parse_va_hex(va_hex)?)?;
                let end = o.checked_add(*len).ok_or_else(|| {
                    RepackError::ModLibrary(format!("{source_label} {va_hex}: offset overflow"))
                })?;
                if end > EG_PAYLOAD_SIZE {
                    return Err(RepackError::ModLibrary(format!(
                        "{source_label} {va_hex}: extent 0x{o:X}..0x{end:X} outside EG payload"
                    )));
                }
                let preimage_sha = sha256_hex(&stock_eg[o..end]);
                if &preimage_sha[..16] != old_sha16.as_str() {
                    return Err(RepackError::VerificationFailed(format!(
                        "{source_label} {va_hex}: stock preimage SHA-256 prefix mismatch (expected {old_sha16}, got {})",
                        &preimage_sha[..16]
                    )));
                }
                mark_bitmap_range(&mut owned_bits, o, end, &format!("{source_label} {va_hex}"))?;
                apply_xor_mask_into(stock_eg, &mut mod_eg, o, mask_hex, *len)?;
                total_records += 1;
                total_bytes_patched += *len;
            }
            Ok(())
        };

    for bid in &resolved.selected_banks {
        let bmeta = &lib.header.banks[lib.bank_index_by_id[bid]];
        if bmeta.uses_af_slots {
            af_enabled = true;
            continue;
        }
        let (payload, _sha) = load_and_verify_bank(lib, bid)?;
        let records = with_copies(stock_eg, payload.records, &payload.copies)?;
        apply_records(&format!("bank/{bid}"), &records)?;
    }
    if let Some(region) = &resolved.wifi_region {
        apply_records(WIFI_REGION_ID, &[wifi_region::record(region)?])?;
    }

    let (glue_payload, _sha) = load_and_verify_glue(lib, resolved.glue_mask)?;
    let records = with_copies(stock_eg, glue_payload.records, &glue_payload.copies)?;
    apply_records(&format!("glue/mask_{:02}", resolved.glue_mask), &records)?;

    if af_enabled {
        validate_af_selection(af_selection)?;
        for slot in &lib.header.af_slots {
            let var_id = af_selection.variant_for(&slot.id);
            if var_id == "stock" {
                continue;
            }
            let (recs, _sha) = load_and_verify_af_variant(lib, &slot.id, var_id)?;
            for rec in &recs {
                let o = va_to_eg_offset(rec.va)?;
                let len = rec.xor_bytes.len();
                let end = o + len;
                if end > EG_PAYLOAD_SIZE {
                    return Err(RepackError::ModLibrary(format!(
                        "af/{}/{} 0x{:X}: extent exceeds EG payload",
                        slot.id, var_id, rec.va
                    )));
                }
                let actual_pre8 = sha256_prefix8(&stock_eg[o..end]);
                if actual_pre8 != rec.preimage_sha8 {
                    return Err(RepackError::VerificationFailed(format!(
                        "af/{}/{} 0x{:X}: stock preimage SHA-256 prefix mismatch",
                        slot.id, var_id, rec.va
                    )));
                }
                mark_bitmap_range(
                    &mut owned_bits,
                    o,
                    end,
                    &format!("af/{}/{} 0x{:X}", slot.id, var_id, rec.va),
                )?;
                for (i, &m) in rec.xor_bytes.iter().enumerate() {
                    mod_eg[o + i] = stock_eg[o + i] ^ m;
                }
                total_records += 1;
                total_bytes_patched += len;
            }
        }
    }

    if resolved.needs_w2_patch {
        let w2_off = va_to_eg_offset(lib.header.w2_site_va)?;
        let stock_ep = encode_w2_endpoint(lib.header.w2_stock_end)?;
        if stock_eg[w2_off..w2_off + 8] != stock_ep {
            return Err(RepackError::StockEgMismatch(format!(
                "stock EG W2 endpoint at 0x{:X} does not match expected _endpoint(0x{:X})",
                lib.header.w2_site_va, lib.header.w2_stock_end
            )));
        }
        mark_bitmap_range(&mut owned_bits, w2_off, w2_off + 8, "dynamic-w2-endpoint")?;
        let new_ep = encode_w2_endpoint(resolved.effective_w2_end)?;
        mod_eg[w2_off..w2_off + 8].copy_from_slice(&new_ep);
        total_records += 1;
        total_bytes_patched += 8;
    }

    if let Some(region) = &resolved.wifi_region {
        wifi_region::check_written(&mod_eg, region)?;
    }
    Ok((mod_eg, owned_bits, total_records, total_bytes_patched))
}

// =============================================================================
// Independent Stock-vs-Candidate Pair Verification (Z8 v0.4.0 `verify.py` Parity)
// =============================================================================

/// Independently verify a `(stock Z_f_0301.bin, candidate Z_f_0301.bin)` pair.
///
/// Mirrors `XinmiaoZhao/NikonFirmwarePatch/verify.py` (v0.4.0) for Nikon Zf C 3.01:
/// - Verifies outer package size, magic, header prefix `[0..0x240]`, rev-32B field, and LCG tail.
/// - Proves all 4 non-EG firmware modules (`ex2110`, `_tps00`, `vr2110`, `li2110`) and container
///   directory outside `0x70` EG label and body CRC-16 are **100% byte-identical to stock**.
/// - When key material is supplied, decrypts both bodies, verifies `SHA-1(body || K8)`, all 5
///   component CRC-16s, whole-body CRC-16, 3 coherent EG version sites, directory label `0x70`,
///   and EG CRC-16.
/// - When `expected_banks` is provided (or in stock-only full-release mode), proves **every single
///   byte of the 79,144,343-byte EG outside declared bank + glue + AF slots + W2 + 3 version sites
///   + EG CRC is 100% byte-identical to stock** (`all_non_patch_eg_bytes_preserved == true`) AND
///     every byte inside declared patch windows matches the expected XOR mask.
///
pub fn verify_pair(req: &VerifyPairRequest) -> Result<PairVerificationReport, RepackError> {
    if req.expected_wifi_region.is_some() && req.expected_banks.is_none() {
        return Err(RepackError::ModSelection(
            "name the mod banks as well to check a Wi-Fi region".into(),
        ));
    }
    let lib = container()?;
    let mut steps: Vec<VerificationStep> = Vec::new();
    let mut step_no: u8 = 1;

    let (stock_raw, stock_sha) = read_and_verify_stock_package(&req.stock_package_path)?;
    let (cand_raw, cand_sha) = read_candidate_package(&req.candidate_package_path)?;

    let magic_ok = cand_raw[..4] == PACKAGE_MAGIC;
    let rev32_ok = check_header_reversed_32b(&cand_raw);
    let prefix_ok = cand_raw[..HEADER_DIGEST_START] == stock_raw[..HEADER_DIGEST_START];
    let mut cand_digest = [0u8; 20];
    cand_digest.copy_from_slice(&cand_raw[HEADER_DIGEST_START..HEADER_DIGEST_END]);
    let lcg_tail_ok = lcg_tail(&cand_digest) == cand_raw[HEADER_TAIL_START..HEADER_TAIL_END];
    let header_invariants_ok = magic_ok && rev32_ok && prefix_ok && lcg_tail_ok;
    if !header_invariants_ok {
        return Err(RepackError::VerificationFailed(format!(
            "candidate header invariant check failed (magic={magic_ok}, rev32={rev32_ok}, prefix_eq_stock={prefix_ok}, lcg_tail={lcg_tail_ok})"
        )));
    }
    steps.push(VerificationStep {
        step: step_no,
        name: "Outer package & header invariants".to_string(),
        passed: true,
        detail: "Size 107,820,261 B, magic 42 06 01 F5, header [0..0x240] identical to stock, rev-32B and LCG tail PASS.".to_string(),
        sha256: Some(cand_sha.clone()),
    });
    step_no += 1;

    if let Some(ref key_input) = req.key_material {
        let key = LoadedKeyMaterial::load(key_input)?;
        let (stock_header, mut stock_body) = split_package(stock_raw);
        key.transform_body_in_place(&mut stock_body)?;
        if key.body_digest(&stock_body) != stock_header[HEADER_DIGEST_START..HEADER_DIGEST_END] {
            return Err(RepackError::KeyDigestMismatch);
        }
        if sha256_hex(&stock_body) != STOCK_BODY_SHA256 {
            return Err(RepackError::StockBodyShaMismatch);
        }
        let eg_end = EG_BODY_OFFSET + EG_SIZE_WITH_CRC;
        let stock_eg_sha = sha256_hex(&stock_body[EG_BODY_OFFSET..eg_end]);
        if stock_eg_sha != STOCK_EG_SHA256 {
            return Err(RepackError::StockEgMismatch(format!(
                "stock EG SHA-256 mismatch: {stock_eg_sha}"
            )));
        }

        let (cand_header, mut cand_body) = split_package(cand_raw);
        key.transform_body_in_place(&mut cand_body)?;
        if key.body_digest(&cand_body) != cand_header[HEADER_DIGEST_START..HEADER_DIGEST_END] {
            return Err(RepackError::VerificationFailed(
                "candidate SHA-1(body || K8) does not match package header digest".to_string(),
            ));
        }
        let cand_body_info = inspect_body(&cand_body, true)?;
        let all_five_ok = cand_body_info.components.len() == 5
            && cand_body_info.components.iter().all(|c| c.crc16_ok);
        let body_crc_ok = cand_body_info.whole_body_crc16_ok && cand_body_info.trailing_zeros_ok;
        if !all_five_ok || !body_crc_ok {
            return Err(RepackError::VerificationFailed(
                "candidate inner body or 5-component CRC-16 verification failed".to_string(),
            ));
        }
        steps.push(VerificationStep {
            step: step_no,
            name: "Decrypt, SHA-1(body||K8) & 5-component CRCs".to_string(),
            passed: true,
            detail: "SHA-1(body||K8), all 5 component CRC-16s, whole-body CRC-16, and trailing 14 zero bytes PASS.".to_string(),
            sha256: Some(cand_body_info.sha256.clone()),
        });
        step_no += 1;

        let mut other_diff_at: Option<usize> = None;
        for (i, (&sb, &cb)) in stock_body.iter().zip(cand_body.iter()).enumerate() {
            if sb != cb {
                let in_label = (EG_LABEL_OFFSET..EG_LABEL_OFFSET + EG_LABEL_LEN).contains(&i);
                let in_eg = (EG_BODY_OFFSET..EG_BODY_OFFSET + EG_SIZE_WITH_CRC).contains(&i);
                let in_body_crc = (BODY_SIZE - 16..BODY_SIZE - 14).contains(&i);
                if !in_label && !in_eg && !in_body_crc {
                    other_diff_at = Some(i);
                    break;
                }
            }
        }
        if let Some(off) = other_diff_at {
            return Err(RepackError::VerificationFailed(format!(
                "non-EG body byte modified at plaintext body offset 0x{off:X} (4 other modules must be untouched)"
            )));
        }
        steps.push(VerificationStep {
            step: step_no,
            name: "Preserve all 4 non-EG modules".to_string(),
            passed: true,
            detail: "Verified ex2110, _tps00, vr2110, li2110 and container metadata outside 0x70 label & body CRC are 100% byte-identical to stock.".to_string(),
            sha256: None,
        });
        step_no += 1;

        // Everything after the EG was compared above. Free it before the expected EG is built.
        for body in [&mut stock_body, &mut cand_body] {
            body.truncate(eg_end);
            body.shrink_to_fit();
        }
        let stock_eg = &stock_body[EG_BODY_OFFSET..];
        let cand_eg = &cand_body[EG_BODY_OFFSET..];
        let eg_info = inspect_eg_bytes(cand_eg)?;
        if !eg_info.crc16_ok {
            return Err(RepackError::VerificationFailed(
                "candidate EG CRC-16/XMODEM check failed".to_string(),
            ));
        }
        let detected_ver = eg_info.coherent_version.clone().ok_or_else(|| {
            RepackError::VerificationFailed(
                "candidate EG 3 version sites are not coherent".to_string(),
            )
        })?;
        if let Some(ref exp_ver) = req.expected_version {
            validate_version_str(exp_ver)?;
            if &detected_ver != exp_ver {
                return Err(RepackError::VerificationFailed(format!(
                    "candidate EG version mismatch: expected {exp_ver}, found {detected_ver}"
                )));
            }
        }
        let expected_label = directory_label_for_version(&detected_ver)?;
        if &cand_body[EG_LABEL_OFFSET..EG_LABEL_OFFSET + EG_LABEL_LEN] != expected_label.as_bytes()
        {
            return Err(RepackError::VerificationFailed(format!(
                "directory label at 0x70 does not match {expected_label}"
            )));
        }
        steps.push(VerificationStep {
            step: step_no,
            name: "EG CRC-16, 3 version sites & 0x70 label".to_string(),
            passed: true,
            detail: format!(
                "Coherent Ver.{detected_ver} across all 3 sites, label {expected_label}, EG CRC-16 residue 0x0000."
            ),
            sha256: Some(eg_info.sha256_with_crc.clone()),
        });
        step_no += 1;

        let (
            selected_banks_opt,
            af_sel_opt,
            glue_mask_opt,
            eff_w2_opt,
            all_non_patch_preserved,
            expected_patch_matched,
            unexpected_diff_bytes,
            accounted_eg_patch_bytes,
            official_hash_matched,
        ) = if let Some(ref bank_ids) = req.expected_banks {
            let resolved = resolve_bank_selection(bank_ids)?
                .with_wifi_region(req.expected_wifi_region.as_deref())?;
            let af_sel = req
                .expected_af_selection
                .clone()
                .unwrap_or_else(AfModelSelection::default_recommended);
            let af_active = resolved.selected_banks.iter().any(|b| b == AF_BANK_ID);

            let (mut expected_eg, mut allowed_bits, _recs, mut accounted_bytes) =
                apply_resolved_banks_to_eg(lib, stock_eg, &resolved, &af_sel)?;

            if detected_ver != STOCK_VERSION_STR {
                let mut new_ver_rec = [0u8; VERSION_RECORD_LEN];
                new_ver_rec[..4].copy_from_slice(VERSION_PREFIX);
                new_ver_rec[4..].copy_from_slice(detected_ver.as_bytes());
                for spec in VERSION_SITES {
                    mark_bitmap_range(
                        &mut allowed_bits,
                        spec.offset,
                        spec.offset + VERSION_RECORD_LEN,
                        "eg-version-site",
                    )?;
                    expected_eg[spec.offset..spec.offset + VERSION_RECORD_LEN]
                        .copy_from_slice(&new_ver_rec);
                    accounted_bytes += VERSION_RECORD_LEN;
                }
            }
            let eg_crc = crc16_xmodem(&expected_eg[..EG_PAYLOAD_SIZE]);
            expected_eg[EG_PAYLOAD_SIZE..EG_SIZE_WITH_CRC].copy_from_slice(&eg_crc.to_be_bytes());
            mark_bitmap_range(&mut allowed_bits, EG_PAYLOAD_SIZE, EG_SIZE_WITH_CRC, "eg-crc16")?;
            accounted_bytes += 2;

            let mut unexpected_diffs = 0usize;
            let mut patch_mismatches = 0usize;
            let mut first_unexpected: Option<usize> = None;
            let mut first_patch_mismatch: Option<usize> = None;

            for pos in 0..EG_SIZE_WITH_CRC {
                if bitmap_is_set(&allowed_bits, pos) {
                    if cand_eg[pos] != expected_eg[pos] {
                        patch_mismatches += 1;
                        if first_patch_mismatch.is_none() {
                            first_patch_mismatch = Some(pos);
                        }
                    }
                } else if cand_eg[pos] != stock_eg[pos] {
                    unexpected_diffs += 1;
                    if first_unexpected.is_none() {
                        first_unexpected = Some(pos);
                    }
                }
            }

            if unexpected_diffs > 0 {
                return Err(RepackError::VerificationFailed(format!(
                    "found {unexpected_diffs} unexpected EG byte diffs outside declared bank/glue/AF/W2/version/CRC windows (first at EG offset 0x{:X})",
                    first_unexpected.unwrap()
                )));
            }
            if patch_mismatches > 0 {
                return Err(RepackError::VerificationFailed(format!(
                    "found {patch_mismatches} mismatched patch bytes inside declared bank/glue/AF/W2/version/CRC windows (first at EG offset 0x{:X})",
                    first_patch_mismatch.unwrap()
                )));
            }

            let official_match = if resolved.all_banks_selected && af_sel.is_default_recommended() {
                lib.index.versions.get(&detected_ver).map(|v| {
                    v.package_sha256 == cand_sha && v.eg_sha256 == eg_info.sha256_with_crc
                })
            } else {
                None
            };
            if official_match == Some(false) {
                return Err(RepackError::VerificationFailed(format!(
                    "full-release {detected_ver} failed official SHA-256 parity check"
                )));
            }

            steps.push(VerificationStep {
                step: step_no,
                name: "Exact EG byte-for-byte diff accounting".to_string(),
                passed: true,
                detail: format!(
                    "0 unexpected EG bytes outside {accounted_bytes} accounted patch bytes; 100% exact match for banks {:?} (glue mask {}, W2 0x{:X}).",
                    resolved.selected_banks, resolved.glue_mask, resolved.effective_w2_end
                ),
                sha256: Some(eg_info.sha256_with_crc.clone()),
            });

            (
                Some(resolved.selected_banks),
                if af_active { Some(af_sel) } else { None },
                Some(resolved.glue_mask),
                Some(format!("0x{:08x}", resolved.effective_w2_end)),
                true,
                Some(true),
                0usize,
                accounted_bytes,
                official_match,
            )
        } else {
            steps.push(VerificationStep {
                step: step_no,
                name: "EG diff accounting (no bank list specified)".to_string(),
                passed: true,
                detail: "Pass --banks or --all to assert exact byte-for-byte EG patch accounting.".to_string(),
                sha256: None,
            });
            (None, None, None, None, true, None, 0usize, 0usize, None)
        };

        return Ok(PairVerificationReport {
            passed: true,
            stock_package_sha256: stock_sha,
            candidate_package_sha256: cand_sha,
            stock_eg_sha256: Some(stock_eg_sha),
            candidate_eg_sha256: Some(eg_info.sha256_with_crc),
            decrypted_verification: true,
            target_version: Some(detected_ver),
            directory_label: Some(expected_label),
            selected_banks: selected_banks_opt,
            af_selection: af_sel_opt,
            wifi_region: req.expected_wifi_region.clone(),
            glue_mask: glue_mask_opt,
            effective_w2_end: eff_w2_opt,
            header_invariants_ok: true,
            k8_digest_ok: Some(true),
            lcg_tail_ok: true,
            all_five_component_crcs_ok: Some(true),
            body_crc_ok: Some(true),
            eg_crc_ok: Some(true),
            version_sites_ok: Some(true),
            other_modules_preserved: true,
            all_non_patch_eg_bytes_preserved: all_non_patch_preserved,
            expected_patch_bytes_matched: expected_patch_matched,
            unexpected_diff_bytes,
            accounted_eg_patch_bytes,
            official_hash_matched,
            steps,
        });
    }

    // =========================================================================
    // Stock-Only Ciphertext Pair Verification (no key material — CTR XOR linearity)
    // =========================================================================
    let mut other_diff_at: Option<usize> = None;
    for pos in BODY_OFFSET..PACKAGE_SIZE {
        if stock_raw[pos] != cand_raw[pos] {
            let body_pos = pos - BODY_OFFSET;
            let in_label = (EG_LABEL_OFFSET..EG_LABEL_OFFSET + EG_LABEL_LEN).contains(&body_pos);
            let in_eg = (EG_BODY_OFFSET..EG_BODY_OFFSET + EG_SIZE_WITH_CRC).contains(&body_pos);
            let in_body_crc = (BODY_SIZE - 16..BODY_SIZE - 14).contains(&body_pos);
            if !in_label && !in_eg && !in_body_crc {
                other_diff_at = Some(body_pos);
                break;
            }
        }
    }
    if let Some(off) = other_diff_at {
        return Err(RepackError::VerificationFailed(format!(
            "ciphertext byte outside EG/label/body-CRC modified at body offset 0x{off:X} (4 non-EG modules must be untouched)"
        )));
    }
    steps.push(VerificationStep {
        step: step_no,
        name: "Preserve all 4 non-EG modules (ciphertext XOR)".to_string(),
        passed: true,
        detail: "Verified ex2110, _tps00, vr2110, li2110 and container directory outside 0x70 label & body CRC are 100% identical to stock.".to_string(),
        sha256: None,
    });
    step_no += 1;

    let bank_ids: Vec<String> = match req.expected_banks {
        Some(ref ids) => ids.clone(),
        None => all_bank_ids()?,
    };
    let resolved = resolve_bank_selection(&bank_ids)?
        .with_wifi_region(req.expected_wifi_region.as_deref())?;
    let af_sel = req
        .expected_af_selection
        .clone()
        .unwrap_or_else(AfModelSelection::default_recommended);
    let af_active = resolved.selected_banks.iter().any(|b| b == AF_BANK_ID);

    let target_version: Option<String> = if let Some(ref v) = req.expected_version {
        validate_version_str(v)?;
        Some(v.clone())
    } else if resolved.all_banks_selected && af_sel.is_default_recommended() {
        lib.index
            .versions
            .iter()
            .find(|(_, info)| info.package_sha256 == cand_sha)
            .map(|(v, _)| v.clone())
    } else {
        None
    };

    let mut allowed_bits = vec![0u8; EG_SIZE_WITH_CRC.div_ceil(8)];
    let mut expected_eg_xor = vec![0u8; EG_SIZE_WITH_CRC];
    // Without the key, bytes copied from another place cannot be compared, only their place.
    let mut copied_bits = vec![0u8; EG_SIZE_WITH_CRC.div_ceil(8)];
    let mut copied_bytes = 0usize;
    let mut accounted_bytes = 0usize;

    let mut stage_records = |label: &str,
                             records: &[XorRecord],
                             copies: &[StockCopy]|
     -> Result<(), RepackError> {
        for &(record, at, _, len) in copies {
            let bad = || RepackError::ModLibrary(format!("{label}: invalid copy"));
            let (va_hex, size, ..) = records.get(record).ok_or_else(bad)?;
            if at + len > *size {
                return Err(bad());
            }
            let o = va_to_eg_offset(parse_va_hex(va_hex)?)? + at;
            mark_bitmap_range(&mut copied_bits, o, o + len, label)?;
            copied_bytes += len;
        }
        for (va_hex, len, _old_sha16, mask_hex) in records {
            let o = va_to_eg_offset(parse_va_hex(va_hex)?)?;
            let end = o + *len;
            mark_bitmap_range(&mut allowed_bits, o, end, &format!("{label} {va_hex}"))?;
            let mask = hex::decode(mask_hex)
                .map_err(|e| RepackError::ModLibrary(format!("invalid hex at {va_hex}: {e}")))?;
            expected_eg_xor[o..end].copy_from_slice(&mask);
            accounted_bytes += *len;
        }
        Ok(())
    };

    for bid in &resolved.selected_banks {
        let bmeta = &lib.header.banks[lib.bank_index_by_id[bid]];
        if bmeta.uses_af_slots {
            continue;
        }
        let (payload, _sha) = load_and_verify_bank(lib, bid)?;
        stage_records(&format!("bank/{bid}"), &payload.records, &payload.copies)?;
    }
    if let Some(region) = &resolved.wifi_region {
        stage_records(WIFI_REGION_ID, &[wifi_region::record(region)?], &[])?;
    }
    let (glue_payload, _sha) = load_and_verify_glue(lib, resolved.glue_mask)?;
    stage_records(
        &format!("glue/mask_{:02}", resolved.glue_mask),
        &glue_payload.records,
        &glue_payload.copies,
    )?;

    if af_active {
        validate_af_selection(&af_sel)?;
        for slot in &lib.header.af_slots {
            let var_id = af_sel.variant_for(&slot.id);
            if var_id == "stock" {
                continue;
            }
            let (recs, _sha) = load_and_verify_af_variant(lib, &slot.id, var_id)?;
            for rec in &recs {
                let o = va_to_eg_offset(rec.va)?;
                let len = rec.xor_bytes.len();
                let end = o + len;
                mark_bitmap_range(
                    &mut allowed_bits,
                    o,
                    end,
                    &format!("af/{}/{} 0x{:X}", slot.id, var_id, rec.va),
                )?;
                expected_eg_xor[o..end].copy_from_slice(&rec.xor_bytes);
                accounted_bytes += len;
            }
        }
    }

    if resolved.needs_w2_patch {
        let w2_off = va_to_eg_offset(lib.header.w2_site_va)?;
        mark_bitmap_range(&mut allowed_bits, w2_off, w2_off + 8, "dynamic-w2-endpoint")?;
        let stock_ep = encode_w2_endpoint(lib.header.w2_stock_end)?;
        let new_ep = encode_w2_endpoint(resolved.effective_w2_end)?;
        for i in 0..8 {
            expected_eg_xor[w2_off + i] = stock_ep[i] ^ new_ep[i];
        }
        accounted_bytes += 8;
    }

    let mut version_sites_checked = None;
    let mut dir_label_opt = None;
    if let Some(ref ver) = target_version {
        let expected_label = directory_label_for_version(ver)?;
        for i in 0..EG_LABEL_LEN {
            let expected_xor = STOCK_EG_LABEL.as_bytes()[i] ^ expected_label.as_bytes()[i];
            let actual_xor = stock_raw[BODY_OFFSET + EG_LABEL_OFFSET + i]
                ^ cand_raw[BODY_OFFSET + EG_LABEL_OFFSET + i];
            if actual_xor != expected_xor {
                return Err(RepackError::VerificationFailed(format!(
                    "ciphertext directory label at 0x70 does not match {expected_label}"
                )));
            }
        }
        dir_label_opt = Some(expected_label);

        if ver != STOCK_VERSION_STR {
            let mut old_rec = [0u8; VERSION_RECORD_LEN];
            old_rec[..4].copy_from_slice(VERSION_PREFIX);
            old_rec[4..].copy_from_slice(STOCK_VERSION_STR.as_bytes());
            let mut new_rec = [0u8; VERSION_RECORD_LEN];
            new_rec[..4].copy_from_slice(VERSION_PREFIX);
            new_rec[4..].copy_from_slice(ver.as_bytes());
            for spec in VERSION_SITES {
                mark_bitmap_range(
                    &mut allowed_bits,
                    spec.offset,
                    spec.offset + VERSION_RECORD_LEN,
                    "eg-version-site",
                )?;
                for i in 0..VERSION_RECORD_LEN {
                    expected_eg_xor[spec.offset + i] = old_rec[i] ^ new_rec[i];
                }
                accounted_bytes += VERSION_RECORD_LEN;
            }
        }
        version_sites_checked = Some(true);
    }

    let mut unexpected_diffs = 0usize;
    let mut patch_mismatches = 0usize;
    let mut first_unexpected: Option<usize> = None;
    let mut first_patch_mismatch: Option<usize> = None;
    for pos in 0..EG_PAYLOAD_SIZE {
        let actual_xor = stock_raw[EG_PACKAGE_OFFSET + pos] ^ cand_raw[EG_PACKAGE_OFFSET + pos];
        if bitmap_is_set(&allowed_bits, pos) {
            if actual_xor != expected_eg_xor[pos] && !bitmap_is_set(&copied_bits, pos) {
                patch_mismatches += 1;
                if first_patch_mismatch.is_none() {
                    first_patch_mismatch = Some(pos);
                }
            }
        } else {
            let in_ver_site = target_version.is_none()
                && VERSION_SITES
                    .iter()
                    .any(|s| (s.offset..s.offset + VERSION_RECORD_LEN).contains(&pos));
            if !in_ver_site && actual_xor != 0 {
                unexpected_diffs += 1;
                if first_unexpected.is_none() {
                    first_unexpected = Some(pos);
                }
            }
        }
    }
    if unexpected_diffs > 0 {
        return Err(RepackError::VerificationFailed(format!(
            "found {unexpected_diffs} unexpected EG bytes outside declared bank/glue/AF/W2/version windows (first at EG offset 0x{:X})",
            first_unexpected.unwrap()
        )));
    }
    if patch_mismatches > 0 {
        return Err(RepackError::VerificationFailed(format!(
            "found {patch_mismatches} mismatched patch XOR bytes (first at EG offset 0x{:X})",
            first_patch_mismatch.unwrap()
        )));
    }
    steps.push(VerificationStep {
        step: step_no,
        name: "Exact EG ciphertext XOR diff accounting".to_string(),
        passed: true,
        detail: format!(
            "0 unexpected EG bytes outside {accounted_bytes} accounted patch bytes; exact XOR match for banks {:?} (glue mask {}, W2 0x{:X}). {copied_bytes} bytes repeated from Nikon's firmware can only be compared with the key.",
            resolved.selected_banks, resolved.glue_mask, resolved.effective_w2_end
        ),
        sha256: None,
    });
    step_no += 1;

    let official_hash_matched = if resolved.all_banks_selected && af_sel.is_default_recommended() {
        if let Some(ref ver) = target_version {
            if let Some(expected) = lib.index.versions.get(ver) {
                if cand_sha != expected.package_sha256 {
                    return Err(RepackError::VerificationFailed(format!(
                        "official {ver} package SHA-256 mismatch: expected {}, got {cand_sha}",
                        expected.package_sha256
                    )));
                }
                steps.push(VerificationStep {
                    step: step_no,
                    name: "Official full-release SHA-256 parity".to_string(),
                    passed: true,
                    detail: format!(
                        "Exact bit-for-bit match with official {} {ver} package SHA-256.",
                        RELEASE
                    ),
                    sha256: Some(cand_sha.clone()),
                });
                Some(true)
            } else {
                None
            }
        } else {
            None
        }
    } else {
        None
    };

    Ok(PairVerificationReport {
        passed: true,
        stock_package_sha256: stock_sha,
        candidate_package_sha256: cand_sha,
        stock_eg_sha256: None,
        candidate_eg_sha256: None,
        decrypted_verification: false,
        target_version,
        directory_label: dir_label_opt,
        selected_banks: Some(resolved.selected_banks),
        af_selection: if af_active { Some(af_sel) } else { None },
        wifi_region: resolved.wifi_region,
        glue_mask: Some(resolved.glue_mask),
        effective_w2_end: Some(format!("0x{:08x}", resolved.effective_w2_end)),
        header_invariants_ok: true,
        k8_digest_ok: None,
        lcg_tail_ok: true,
        all_five_component_crcs_ok: None,
        body_crc_ok: None,
        eg_crc_ok: None,
        version_sites_ok: version_sites_checked,
        other_modules_preserved: true,
        all_non_patch_eg_bytes_preserved: true,
        expected_patch_bytes_matched: Some(true),
        unexpected_diff_bytes: 0,
        accounted_eg_patch_bytes: accounted_bytes,
        official_hash_matched,
        steps,
    })
}

// =============================================================================
// Unified Bank Build Engine (`build_banks` & `build_full_release_from_stock`)
// =============================================================================

/// Build a modded Nikon Zf C 3.01 package from the embedded `ZFMLIB02` library.
///
/// STRICT KEY REQUIREMENT:
/// Every SD-card firmware package build (`Z_f_0301.bin`) requires user-supplied key material
/// (`--key-json` or `--stream + --k8`) to verify stock decryption, recompute inner CRCs,
/// re-encrypt the body, and authenticate `SHA-1(encrypted_body || K8)` + 12-byte LCG tail.
/// (Only the USB SAPP direct NOR route operates keylessly directly against plaintext camera NOR.)
pub fn build_banks<F>(
    req: &BankBuildRequest,
    on_progress: F,
) -> Result<ModBuildReceipt, RepackError>
where
    F: FnMut(ProgressEvent),
{
    let lib = container()?;
    ensure_safe_output_dir(&req.output_dir)?;
    crate::eg::validate_updatable_c301_version(&req.target_version)?;
    validate_af_selection(&req.af_selection)?;
    let resolved = resolve_bank_selection(&req.selected_banks)?
        .with_wifi_region(req.wifi_region.as_deref())?;
    if req.key_material.is_none() {
        return Err(RepackError::ModSelection(
            "key material (--key-json or --stream + --k8) is required for all SD-card firmware mod builds; only the USB SAPP direct NOR route runs without a key".to_string(),
        ));
    }
    build_banks_with_key_inner(lib, req, resolved, on_progress)
}

fn build_banks_with_key_inner<F>(
    lib: &LoadedContainer,
    req: &BankBuildRequest,
    resolved: ResolvedBankSelection,
    mut on_progress: F,
) -> Result<ModBuildReceipt, RepackError>
where
    F: FnMut(ProgressEvent),
{
    const TOTAL: u8 = 10;
    let mut report = |step: u8, title: &str, detail: String| {
        on_progress(ProgressEvent {
            step,
            total_steps: TOTAL,
            title: title.to_string(),
            detail,
        });
    };

    let key_input = req.key_material.as_ref().ok_or_else(|| {
        RepackError::ModSelection(
            "key material (--key-json or --stream + --k8) is required for custom bank subsets, custom AF variants, custom versions, or --emit-eg".to_string(),
        )
    })?;
    let target_label = directory_label_for_version(&req.target_version)?;
    let af_active = resolved.selected_banks.iter().any(|b| b == AF_BANK_ID);
    let mut steps = Vec::with_capacity(TOTAL as usize);

    // Step 1: Verify stock Z_f_0301.bin
    report(
        1,
        "Verify stock package",
        "Checking stock Z_f_0301.bin size, magic (42 06 01 F5), rev-32B, and SHA-256...".into(),
    );
    let (stock_raw, stock_sha) = read_and_verify_stock_package(&req.stock_package_path)?;
    steps.push(VerificationStep {
        step: 1,
        name: "Verify stock Z_f_0301.bin".to_string(),
        passed: true,
        detail: format!("Size {PACKAGE_SIZE} B, magic 42 06 01 F5, rev-32B, and stock SHA-256 PASS."),
        sha256: Some(stock_sha.clone()),
    });

    // Step 2: Load key material, decrypt stock body, verify SHA-1+K8, LCG tail, 5 components & stock EG
    report(
        2,
        "Decrypt stock body & verify EG",
        format!(
            "Loading runtime key material ({:?}) in memory, decrypting stock body, and verifying stock EG...",
            key_input.mode()
        ),
    );
    let key = LoadedKeyMaterial::load(key_input)?;
    let (stock_header, mut stock_body) = split_package(stock_raw);
    key.transform_body_in_place(&mut stock_body)?;

    let stock_digest = key.body_digest(&stock_body);
    if stock_digest != stock_header[HEADER_DIGEST_START..HEADER_DIGEST_END] {
        return Err(RepackError::KeyDigestMismatch);
    }
    if lcg_tail(&stock_digest) != stock_header[HEADER_TAIL_START..HEADER_TAIL_END] {
        return Err(RepackError::StockLcgTailMismatch);
    }
    if sha256_hex(&stock_body) != STOCK_BODY_SHA256 {
        return Err(RepackError::StockBodyShaMismatch);
    }
    let stock_inspection = inspect_body(&stock_body, true)?;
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
            "stock EG anchor mismatch (found {} at 0x{:X}, SHA-256 {})",
            stock_eg_comp.name,
            stock_eg_comp.plaintext_body_offset,
            stock_eg_comp.sha256_with_crc
        )));
    }
    if &stock_body[EG_LABEL_OFFSET..EG_LABEL_OFFSET + EG_LABEL_LEN] != STOCK_EG_LABEL.as_bytes() {
        return Err(RepackError::StockEgMismatch(
            "stock directory label at 0x70 does not match eg2110_030100.bi".to_string(),
        ));
    }
    let stock_eg = &stock_body[EG_BODY_OFFSET..EG_BODY_OFFSET + EG_SIZE_WITH_CRC];
    let stock_eg_sha = sha256_hex(stock_eg);
    if stock_eg_sha != STOCK_EG_SHA256 {
        return Err(RepackError::StockEgMismatch(format!(
            "extracted stock EG SHA-256 mismatch: expected {STOCK_EG_SHA256}, got {stock_eg_sha}"
        )));
    }
    steps.push(VerificationStep {
        step: 2,
        name: "Decrypt stock body & verify stock EG".to_string(),
        passed: true,
        detail: "SHA-1(body||K8), LCG tail, 5 component CRC-16s, whole-body CRC-16, and stock EG anchor PASS.".to_string(),
        sha256: Some(stock_eg_sha),
    });

    // Step 3: Apply selected banks + glue mask + AF slots + dynamic W2 endpoint onto stock EG
    report(
        3,
        "Apply banks, glue, AF & W2 to EG",
        format!(
            "Applying {} bank(s) + glue/mask_{:02} + dynamic W2 (0x{:X}) onto stock EG...",
            resolved.selected_banks.len(),
            resolved.glue_mask,
            resolved.effective_w2_end
        ),
    );
    let (mut mod_eg, owned_bits, total_records, total_bytes_patched) =
        apply_resolved_banks_to_eg(lib, stock_eg, &resolved, &req.af_selection)?;
    let check = check_build(stock_eg, &mod_eg, &owned_bits)?;
    drop(owned_bits);
    steps.push(VerificationStep {
        step: 3,
        name: "Apply selected banks + glue + AF + W2".to_string(),
        passed: true,
        detail: format!(
            "Applied banks {:?} (glue mask {}, W2 0x{:X}, {total_records} records, {total_bytes_patched} bytes); preimage & non-overlap PASS. {} places, the code around them and {} hooks PASS.",
            resolved.selected_banks, resolved.glue_mask, resolved.effective_w2_end, check.places, check.hooks
        ),
        sha256: None,
    });

    // Step 4: Patch all 3 EG version sites and recompute EG CRC-16/XMODEM
    report(
        4,
        "Patch EG version sites & seal CRC-16",
        format!(
            "Setting all 3 EG version sites to Ver.{} and sealing EG CRC-16/XMODEM...",
            req.target_version
        ),
    );
    let mut old_ver_rec = [0u8; VERSION_RECORD_LEN];
    old_ver_rec[..4].copy_from_slice(VERSION_PREFIX);
    old_ver_rec[4..].copy_from_slice(STOCK_VERSION_STR.as_bytes());

    let mut new_ver_rec = [0u8; VERSION_RECORD_LEN];
    new_ver_rec[..4].copy_from_slice(VERSION_PREFIX);
    new_ver_rec[4..].copy_from_slice(req.target_version.as_bytes());

    for spec in VERSION_SITES {
        if stock_eg[spec.offset..spec.offset + VERSION_RECORD_LEN] != old_ver_rec {
            return Err(RepackError::StockEgMismatch(format!(
                "stock EG version site at 0x{:08X} did not contain Ver.{STOCK_VERSION_STR}",
                spec.offset
            )));
        }
        mod_eg[spec.offset..spec.offset + VERSION_RECORD_LEN].copy_from_slice(&new_ver_rec);
    }

    let eg_crc = crc16_xmodem(&mod_eg[..EG_PAYLOAD_SIZE]);
    mod_eg[EG_PAYLOAD_SIZE..EG_SIZE_WITH_CRC].copy_from_slice(&eg_crc.to_be_bytes());
    let eg_residue = crc16_xmodem(&mod_eg);
    if eg_residue != 0 {
        return Err(RepackError::VerificationFailed(format!(
            "sealed EG CRC-16 residue non-zero (0x{eg_residue:04X})"
        )));
    }
    let eg_info = inspect_eg_bytes(&mod_eg)?;
    if eg_info.coherent_version.as_deref() != Some(req.target_version.as_str()) {
        return Err(RepackError::VerificationFailed(
            "patched EG failed 3-site version coherence check".to_string(),
        ));
    }
    let eg_sha = eg_info.sha256_with_crc.clone();
    steps.push(VerificationStep {
        step: 4,
        name: "Patch 3 EG version sites & seal EG CRC-16".to_string(),
        passed: true,
        detail: format!(
            "Coherent Ver.{} across all 3 sites; EG CRC-16/XMODEM residue 0x0000.",
            req.target_version
        ),
        sha256: Some(eg_sha.clone()),
    });

    // Step 5: Splice EG into body, update 0x70 label, recompute whole-body CRC-16, re-parse 5 components
    report(
        5,
        "Splice EG & rebuild inner body",
        format!(
            "Splicing EG into body at 0x{EG_BODY_OFFSET:X}, setting label {target_label}, recomputing body CRC-16..."
        ),
    );
    let mut new_body = stock_body;
    new_body[EG_BODY_OFFSET..EG_BODY_OFFSET + EG_SIZE_WITH_CRC].copy_from_slice(&mod_eg);
    // The body holds it now. Keep a separate copy only for the extra output file.
    let mod_eg = req.emit_eg.then_some(mod_eg);
    new_body[EG_LABEL_OFFSET..EG_LABEL_OFFSET + EG_LABEL_LEN]
        .copy_from_slice(target_label.as_bytes());
    let body_crc = crc16_xmodem(&new_body[..BODY_SIZE - 16]);
    new_body[BODY_SIZE - 16..BODY_SIZE - 14].copy_from_slice(&body_crc.to_be_bytes());
    new_body[BODY_SIZE - 14..].fill(0);

    let rebuilt_body_info = inspect_body(&new_body, true)?;
    let rebuilt_eg_comp = &rebuilt_body_info.components[2];
    if rebuilt_eg_comp.name != target_label || rebuilt_eg_comp.sha256_with_crc != eg_sha {
        return Err(RepackError::VerificationFailed(
            "re-parsed EG component does not match patched EG".to_string(),
        ));
    }
    steps.push(VerificationStep {
        step: 5,
        name: "Rebuild body & verify 5 components".to_string(),
        passed: true,
        detail: format!(
            "Label {target_label}, all 5 component CRC-16s, and whole-body CRC-16 PASS."
        ),
        sha256: Some(rebuilt_body_info.sha256.clone()),
    });

    // Step 6: Compute SHA-1(new_body || K8), LCG tail, re-encrypt, assemble package & full round-trip verify
    report(
        6,
        "Seal outer header & round-trip verify",
        "Computing SHA-1(body||K8), LCG tail, re-encrypting body, and verifying full decrypt round-trip...".into(),
    );
    let new_digest = key.body_digest(&new_body);
    let new_tail = lcg_tail(&new_digest);
    let candidate_pkg = seal_package(&key, &stock_header, new_body, &rebuilt_body_info.sha256)?;
    let pkg_sha = sha256_hex(&candidate_pkg);
    steps.push(VerificationStep {
        step: 6,
        name: "Re-encrypt & full round-trip verify".to_string(),
        passed: true,
        detail: format!(
            "Header digest {}, LCG tail {}; decrypt + CRC-16 + label round-trip PASS.",
            hex::encode(new_digest),
            hex::encode(new_tail)
        ),
        sha256: Some(pkg_sha.clone()),
    });

    // Step 7: Official full-release parity check (when all 8 selectable banks + default AF + official version)
    let official_ref = if resolved.all_banks_selected && req.af_selection.is_default_recommended() {
        lib.index.versions.get(&req.target_version)
    } else {
        None
    };
    let official_hash_matched = if let Some(expected) = official_ref {
        report(
            7,
            "Verify official full-release hashes",
            format!(
                "Asserting exact package & EG SHA-256 parity with official {} {}...",
                RELEASE, req.target_version
            ),
        );
        if pkg_sha != expected.package_sha256 {
            return Err(RepackError::VerificationFailed(format!(
                "full-release {} package SHA-256 mismatch: expected {}, got {pkg_sha}",
                req.target_version, expected.package_sha256
            )));
        }
        if eg_sha != expected.eg_sha256 {
            return Err(RepackError::VerificationFailed(format!(
                "full-release {} EG SHA-256 mismatch: expected {}, got {eg_sha}",
                req.target_version, expected.eg_sha256
            )));
        }
        steps.push(VerificationStep {
            step: 7,
            name: "Official full-release hash parity".to_string(),
            passed: true,
            detail: format!(
                "Exact bit-for-bit match with official {} {} package SHA-256 AND EG SHA-256.",
                RELEASE, req.target_version
            ),
            sha256: Some(pkg_sha.clone()),
        });
        Some(true)
    } else {
        report(
            7,
            "Check official hash applicability",
            "Custom bank combination, AF variant selection, or non-official version; skipping official full-release hash equality check.".into(),
        );
        steps.push(VerificationStep {
            step: 7,
            name: "Official hash parity (N/A)".to_string(),
            passed: true,
            detail: format!(
                "Bank set {:?} (glue mask {}, {} features) for version {}; internal integrity verified.",
                resolved.selected_banks,
                resolved.glue_mask,
                resolved.total_features,
                req.target_version
            ),
            sha256: None,
        });
        None
    };

    // Step 8: Write outputs into fresh directory, verify disk readback & confirm stock input unchanged
    report(
        8,
        "Write outputs, readback & stock re-hash",
        format!(
            "Writing Z_f_0301.bin{} to {} and verifying disk readback + stock unchanged...",
            if req.emit_eg { " and EG image" } else { "" },
            req.output_dir.display()
        ),
    );
    ensure_safe_output_dir(&req.output_dir)?;
    fs::create_dir_all(&req.output_dir).map_err(|source| RepackError::Io {
        path: req.output_dir.clone(),
        source,
    })?;

    let package_path = req.output_dir.join("Z_f_0301.bin");
    write_file_create_new(&package_path, &candidate_pkg)?;
    drop(candidate_pkg);
    let (pkg_read_len, pkg_read_sha) = sha256_file(&package_path)?;
    if pkg_read_len as usize != PACKAGE_SIZE || pkg_read_sha != pkg_sha {
        return Err(RepackError::VerificationFailed(
            "disk readback SHA-256 mismatch for Z_f_0301.bin".to_string(),
        ));
    }

    let mut sum_entries: Vec<(String, String)> = vec![(pkg_sha.clone(), "Z_f_0301.bin".to_string())];
    let output_eg_path = if let Some(mod_eg) = mod_eg {
        let eg_filename = eg_filename_for_version(&req.target_version)?;
        let eg_path = req.output_dir.join(&eg_filename);
        write_file_create_new(&eg_path, &mod_eg)?;
        let (eg_read_len, eg_read_sha) = sha256_file(&eg_path)?;
        if eg_read_len as usize != EG_SIZE_WITH_CRC || eg_read_sha != eg_sha {
            return Err(RepackError::VerificationFailed(format!(
                "disk readback SHA-256 mismatch for {eg_filename}"
            )));
        }
        sum_entries.push((eg_sha.clone(), eg_filename));
        Some(eg_path)
    } else {
        None
    };

    let (_, recheck_stock_sha) = sha256_file(&req.stock_package_path)?;
    if recheck_stock_sha != stock_sha {
        return Err(RepackError::VerificationFailed(
            "stock input file changed during build!".to_string(),
        ));
    }
    steps.push(VerificationStep {
        step: 8,
        name: "Disk readback & stock unchanged check".to_string(),
        passed: true,
        detail: if let Some(ref ep) = output_eg_path {
            format!(
                "Read back {} and {} match exactly; stock input re-hash unchanged.",
                package_path.display(),
                ep.display()
            )
        } else {
            format!(
                "Read back {} ({pkg_read_len} B) matches; stock input re-hash unchanged.",
                package_path.display()
            )
        },
        sha256: Some(pkg_read_sha),
    });

    // Step 9: Independent Z8 v0.4.0-grade verify_pair check on disk outputs
    report(
        9,
        "Run independent verify_pair check",
        "Decrypting output from disk and verifying 4 non-EG modules + exact 79,144,343-byte EG diff accounting...".into(),
    );
    let pair_report = verify_pair(&VerifyPairRequest {
        stock_package_path: req.stock_package_path.clone(),
        candidate_package_path: package_path.clone(),
        key_material: Some(key_input.clone()),
        expected_banks: Some(resolved.selected_banks.clone()),
        expected_af_selection: Some(req.af_selection.clone()),
        expected_wifi_region: req.wifi_region.clone(),
        expected_version: Some(req.target_version.clone()),
    })?;
    if !pair_report.passed
        || !pair_report.other_modules_preserved
        || !pair_report.all_non_patch_eg_bytes_preserved
        || pair_report.expected_patch_bytes_matched != Some(true)
    {
        return Err(RepackError::VerificationFailed(
            "post-build verify_pair failed".to_string(),
        ));
    }
    steps.push(VerificationStep {
        step: 9,
        name: "Independent verify_pair check".to_string(),
        passed: true,
        detail: format!(
            "other_modules_preserved=true, all_non_patch_eg_bytes_preserved=true, unexpected_diff_bytes=0 ({} accounted EG bytes).",
            pair_report.accounted_eg_patch_bytes
        ),
        sha256: Some(eg_sha.clone()),
    });

    // Step 10: Write SHA256SUMS.txt and receipt.json
    report(
        10,
        "Write SHA256SUMS.txt & receipt.json",
        format!("Writing SHA256SUMS.txt and receipt.json to {}...", req.output_dir.display()),
    );
    let sha256sums_path = req.output_dir.join("SHA256SUMS.txt");
    let sum_refs: Vec<(&str, &str)> = sum_entries
        .iter()
        .map(|(h, n)| (h.as_str(), n.as_str()))
        .collect();
    let sums_text = format_sha256sums(&sum_refs);
    write_file_create_new(&sha256sums_path, sums_text.as_bytes())?;

    let receipt_path = req.output_dir.join("receipt.json");
    steps.push(VerificationStep {
        step: 10,
        name: "Write SHA256SUMS.txt & receipt.json".to_string(),
        passed: true,
        detail: "Wrote SHA256SUMS.txt and receipt.json (PACKAGED_INTERNAL_INTEGRITY_ONLY).".to_string(),
        sha256: None,
    });

    let receipt = ModBuildReceipt {
        schema: MOD_RECEIPT_SCHEMA.to_string(),
        target: TARGET_ID.to_string(),
        model: MODEL_NAME.to_string(),
        base_version: BASE_VERSION.to_string(),
        library_tag: lib.header.tag.clone(),
        library_index_sha256: lib.header.index_sha256.clone(),
        mode: ModBuildMode::CustomWithKey,
        target_version: req.target_version.clone(),
        directory_label: target_label,
        status: AUTH_STATUS.to_string(),
        flashable: false,
        outer_authentication_applied: false,
        official_hash_matched,
        expected_official_package_sha256: official_ref.map(|v| v.package_sha256.clone()),
        expected_official_eg_sha256: official_ref.map(|v| v.eg_sha256.clone()),
        is_full_release: resolved.all_banks_selected && req.af_selection.is_default_recommended(),
        is_minimum_mod: resolved.is_minimum_mod,
        output_dir: req.output_dir.clone(),
        output_package_path: package_path,
        output_eg_path,
        receipt_path: receipt_path.clone(),
        sha256sums_path,
        stock_package_sha256: stock_sha,
        package_sha256: pkg_sha,
        eg_sha256: Some(eg_sha),
        selected_banks: resolved.selected_banks,
        selected_optional_banks: resolved.selected_optional_banks,
        af_selection: if af_active {
            Some(req.af_selection.clone())
        } else {
            None
        },
        wifi_region: resolved.wifi_region,
        glue_mask: resolved.glue_mask,
        effective_w2_end: format!("0x{:08x}", resolved.effective_w2_end),
        resolved_features: resolved.resolved_features,
        antirequisite_warnings: resolved.antirequisite_warnings,
        total_records_applied: total_records,
        total_bytes_patched,
        input_unchanged_during_build: true,
        other_modules_preserved: pair_report.other_modules_preserved,
        all_non_patch_eg_bytes_preserved: pair_report.all_non_patch_eg_bytes_preserved,
        steps,
        safety_notices: default_safety_notices(),
    };

    let mut receipt_json = serde_json::to_string_pretty(&receipt).map_err(|e| {
        RepackError::VerificationFailed(format!("failed to serialize mod receipt JSON: {e}"))
    })?;
    receipt_json.push('\n');
    write_file_create_new(&receipt_path, receipt_json.as_bytes())?;

    Ok(receipt)
}

// =============================================================================
// Keyless Plaintext EG Builder (for Direct USB SAPP NOR Flashing)
// =============================================================================

pub(crate) const NOR_FULL_SIZE: usize = 0x0800_0000; // 128 MiB
pub(crate) const NOR_EG_BASE: usize = 0x0016_0000; // unit 22

#[derive(Debug, Clone)]
pub struct KeylessEgRequest {
    /// Path to a plaintext C 3.01 EG, stock or with `zf-mods` (`79,144,343` B `eg2110_030100.bi`,
    /// `79,144,341` B EG payload, or `134,217,728` B full 128 MiB NOR backup `nor-full-128m.bin`).
    pub stock_eg_path: PathBuf,
    /// Leave AF models that are not from zf-mods as they are, instead of writing the selected ones.
    pub keep_unknown_models: bool,
    pub selected_banks: Vec<String>,
    pub af_selection: AfModelSelection,
    pub wifi_region: Option<String>,
    pub target_version: String,
    pub output_eg_path: PathBuf,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct KeylessEgReceipt {
    pub library_tag: String,
    /// The starting file already held mods, and Nikon's original was rebuilt from it.
    #[serde(default)]
    pub started_from_modded: bool,
    /// AF models in the starting file that are not from zf-mods.
    #[serde(default)]
    pub unknown_models: Vec<String>,
    /// Those of them for which Nikon's original could not be restored.
    #[serde(default)]
    pub unrestored_models: Vec<String>,
    /// They are in the new firmware exactly as they were.
    #[serde(default)]
    pub unknown_models_kept: bool,
    pub target_version: String,
    pub output_eg_path: PathBuf,
    pub eg_full_sha256: String,
    pub eg_payload_sha256: String,
    pub eg_crc16: String,
    pub w2_end: String,
    pub glue_mask: u8,
    pub feature_count: usize,
    pub selected_banks: Vec<String>,
    pub selected_optional_banks: Vec<String>,
    pub af_selection: AfModelSelection,
    #[serde(default)]
    pub wifi_region: Option<String>,
    pub total_records_applied: usize,
    pub total_bytes_patched: usize,
    #[serde(default)]
    pub check: BuildCheck,
}

/// Build a CRC-16-sealed `zf-mods` EG image (`79,144,343` B) directly onto a plaintext C 3.01
/// EG or 128 MiB NOR backup. A file that already holds mods is turned back into Nikon's first.
///
/// Works without any Nikon firmware encryption key.
pub fn build_eg_from_stock_eg(req: &KeylessEgRequest) -> Result<KeylessEgReceipt, RepackError> {
    build_eg_from_stock_eg_with_progress(req, |_, _, _| {})
}

pub fn build_eg_from_stock_eg_with_progress(
    req: &KeylessEgRequest,
    mut on_progress: impl FnMut(usize, usize, &str),
) -> Result<KeylessEgReceipt, RepackError> {
    const TOTAL_STEPS: usize = 5;
    on_progress(1, TOTAL_STEPS, "Verifying the starting firmware");
    let lib = container()?;
    validate_version_str(&req.target_version)?;
    validate_af_selection(&req.af_selection)?;
    let resolved = resolve_bank_selection(&req.selected_banks)?
        .with_wifi_region(req.wifi_region.as_deref())?;

    let io = |source| RepackError::Io { path: req.stock_eg_path.clone(), source };
    let mut file = fs::File::open(&req.stock_eg_path).map_err(io)?;
    let len = file.metadata().map_err(io)?.len() as usize;
    let mut raw_eg = vec![0; len.min(EG_SIZE_WITH_CRC)];
    if len == NOR_FULL_SIZE {
        file.seek(SeekFrom::Start(NOR_EG_BASE as u64)).map_err(io)?;
    } else if len == PACKAGE_SIZE {
        return Err(RepackError::StockEgMismatch(
            "selected file is an encrypted 107,820,261 B Z_f_0301.bin package — keyless USB SAPP expects a plaintext 128 MiB NOR backup (nor-full-128m.bin) or eg2110_030100.bi".to_string(),
        ));
    } else if len != EG_SIZE_WITH_CRC && len != EG_PAYLOAD_SIZE {
        return Err(RepackError::StockEgMismatch(format!(
            "unexpected stock EG/NOR file size {len} B (expected 128 MiB NOR dump, 79,144,343 B eg2110_030100.bi, or 79,144,341 B payload)"
        )));
    }
    file.read_exact(&mut raw_eg).map_err(io)?;
    drop(file);

    let started_from_modded =
        sha256_hex(&raw_eg[..EG_PAYLOAD_SIZE]) != crate::constants::STOCK_EG_PAYLOAD_SHA256;
    let start = clean_eg(raw_eg)?;
    let stock_eg = start.eg;
    let mut af_selection = req.af_selection.clone();
    let unrestored: Vec<_> =
        start.unknown.iter().filter(|m| !m.restored).map(|m| m.name.clone()).collect();
    if !unrestored.is_empty() && !req.keep_unknown_models {
        return Err(RepackError::StockEgMismatch(format!(
            "Nikon's original AF model cannot be restored: {}. Leave the AF model as it is \
             (--keep-unknown-models), or install Nikon's C 3.01 from an SD card first.",
            unrestored.join(", ")
        )));
    }
    let kept = if req.keep_unknown_models { &start.unknown[..] } else { &[] };
    for model in kept {
        af_selection.slots.insert(model.slot.clone(), "stock".into()); // changes nothing there
    }

    on_progress(2, TOTAL_STEPS, "Applying mod banks & AF models");
    let (mut mod_eg, owned, total_records, total_bytes_patched) =
        apply_resolved_banks_to_eg(lib, &stock_eg, &resolved, &af_selection)?;

    on_progress(3, TOTAL_STEPS, "Checking the code around every change");
    let check = check_build(&stock_eg, &mod_eg, &owned)?;
    for model in kept {
        let place = model.place.clone();
        if mod_eg[place.clone()] != stock_eg[place.clone()] {
            return Err(RepackError::VerificationFailed(format!("{} is in use by a mod", model.name)));
        }
        mod_eg[place].copy_from_slice(&model.found);
    }

    on_progress(4, TOTAL_STEPS, "Sealing version & CRC-16");
    let mut old_ver_rec = [0u8; VERSION_RECORD_LEN];
    old_ver_rec[..4].copy_from_slice(VERSION_PREFIX);
    old_ver_rec[4..].copy_from_slice(STOCK_VERSION_STR.as_bytes());

    let mut new_ver_rec = [0u8; VERSION_RECORD_LEN];
    new_ver_rec[..4].copy_from_slice(VERSION_PREFIX);
    new_ver_rec[4..].copy_from_slice(req.target_version.as_bytes());

    for spec in VERSION_SITES {
        if stock_eg[spec.offset..spec.offset + VERSION_RECORD_LEN] != old_ver_rec {
            return Err(RepackError::StockEgMismatch(format!(
                "stock EG version site at 0x{:08X} did not contain Ver.{STOCK_VERSION_STR}",
                spec.offset
            )));
        }
        mod_eg[spec.offset..spec.offset + VERSION_RECORD_LEN].copy_from_slice(&new_ver_rec);
    }
    drop(stock_eg);

    let eg_crc = crc16_xmodem(&mod_eg[..EG_PAYLOAD_SIZE]);
    mod_eg[EG_PAYLOAD_SIZE..EG_SIZE_WITH_CRC].copy_from_slice(&eg_crc.to_be_bytes());
    let residue = crc16_xmodem(&mod_eg);
    if residue != 0 {
        return Err(RepackError::VerificationFailed(format!(
            "sealed EG CRC-16 residue non-zero (0x{residue:04X})"
        )));
    }

    let eg_info = inspect_eg_bytes(&mod_eg)?;
    if eg_info.coherent_version.as_deref() != Some(req.target_version.as_str()) {
        return Err(RepackError::VerificationFailed(
            "patched EG failed 3-site version coherence check".to_string(),
        ));
    }

    if resolved.all_banks_selected && af_selection.is_default_recommended() {
        if let Some(expected) = lib.index.versions.get(&req.target_version) {
            if eg_info.sha256_with_crc != expected.eg_sha256 {
                return Err(RepackError::VerificationFailed(format!(
                    "full-release {} EG SHA-256 mismatch: expected {}, got {}",
                    req.target_version, expected.eg_sha256, eg_info.sha256_with_crc
                )));
            }
        }
    }

    if let Some(parent) = req.output_eg_path.parent() {
        fs::create_dir_all(parent).map_err(|source| RepackError::Io {
            path: parent.to_path_buf(),
            source,
        })?;
    }
    write_file_create_new(&req.output_eg_path, &mod_eg)?;
    let (size, digest) = sha256_file(&req.output_eg_path)?;
    if size != EG_SIZE_WITH_CRC as u64 || digest != eg_info.sha256_with_crc {
        return Err(RepackError::VerificationFailed(
            "disk readback mismatch for built EG".into(),
        ));
    }
    on_progress(5, TOTAL_STEPS, "Verified EG readback");

    Ok(KeylessEgReceipt {
        library_tag: lib.header.tag.clone(),
        started_from_modded,
        unknown_models_kept: !kept.is_empty(),
        unrestored_models: unrestored,
        unknown_models: start.unknown.into_iter().map(|model| model.name).collect(),
        target_version: req.target_version.clone(),
        output_eg_path: req.output_eg_path.clone(),
        eg_full_sha256: eg_info.sha256_with_crc,
        eg_payload_sha256: eg_info.payload_sha256,
        eg_crc16: format!("{eg_crc:04x}"),
        w2_end: format!("0x{:08x}", resolved.effective_w2_end),
        glue_mask: resolved.glue_mask,
        feature_count: resolved.resolved_features.len(),
        selected_banks: resolved.selected_banks,
        selected_optional_banks: resolved.selected_optional_banks,
        af_selection: req.af_selection.clone(),
        wifi_region: resolved.wifi_region,
        total_records_applied: total_records,
        total_bytes_patched,
        check,
    })
}

#[cfg(test)]
mod build_check_tests {
    use super::*;

    #[test]
    fn a_change_beside_a_mod_or_a_hook_into_nothing_is_refused() {
        const NOP: [u8; 4] = [0x1F, 0x20, 0x03, 0xD5];
        let mut stock = vec![0; EG_PAYLOAD_SIZE];
        for at in (0..64).step_by(4) {
            stock[at..at + 4].copy_from_slice(&NOP);
        }
        let mut built = stock.clone();
        let mut owned = vec![0; EG_SIZE_WITH_CRC.div_ceil(8)];
        built[16..20].copy_from_slice(&0x1400_0040_u32.to_le_bytes()); // b +0x100
        mark_bitmap_range(&mut owned, 16, 20, "hook").unwrap();
        let error = check_build(&stock, &built, &owned).unwrap_err().to_string();
        assert!(error.contains("0x40160010 leads to an empty area"), "{error}");
        built[272..276].copy_from_slice(&NOP);
        assert!(check_build(&stock, &built, &owned).unwrap_err().to_string().contains("beside a mod"));
        mark_bitmap_range(&mut owned, 272, 276, "code").unwrap();
        let check = check_build(&stock, &built, &owned).unwrap();
        assert_eq!((check.places, check.hooks), (2, 1));
    }

    /// Every selection of mods must pass, not only the complete one.
    #[test]
    #[ignore = "set ZF_STOCK_EG to Nikon's C 3.01 EG"]
    fn every_selection_is_ready_to_build() {
        let stock = fs::read(std::env::var_os("ZF_STOCK_EG").unwrap()).unwrap();
        let lib = container().unwrap();
        let banks: Vec<String> = lib
            .header
            .banks
            .iter()
            .filter(|b| b.id != lib.header.base_bank_id)
            .map(|b| b.id.clone())
            .collect();
        let next = std::sync::atomic::AtomicUsize::new(0);
        std::thread::scope(|scope| {
            for _ in 0..4 {
                scope.spawn(|| loop {
                    let mask = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if mask >= 1 << banks.len() {
                        break;
                    }
                    let chosen: Vec<_> =
                        (0..banks.len()).filter(|i| mask >> i & 1 == 1).map(|i| banks[i].clone()).collect();
                    let resolved = resolve_bank_selection(&chosen).unwrap();
                    let af = AfModelSelection::default_recommended();
                    let (built, owned, ..) = apply_resolved_banks_to_eg(lib, &stock, &resolved, &af).unwrap();
                    let check = check_build(&stock, &built, &owned).unwrap_or_else(|e| panic!("{chosen:?}: {e}"));
                    assert!(check.hooks > 0, "{chosen:?}");
                });
            }
        });
        println!("{} selections", 1 << banks.len());
    }
}
