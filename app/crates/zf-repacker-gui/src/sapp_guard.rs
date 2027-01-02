// Host-side review of SAPP inputs and dry-run results. No device I/O here.
use serde_json::Value;
use std::fs;
use std::io::{Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use zf_repacker_core::constants::{
    EG_PAYLOAD_SIZE, EG_SIZE_WITH_CRC, PACKAGE_SIZE, STOCK_EG_PAYLOAD_SHA256, STOCK_EG_SHA256,
};
use zf_repacker_core::crypto::crc16_xmodem;
use zf_repacker_core::eg::inspect_eg_bytes;
use zf_repacker_core::sd::CardFormat;
use zf_repacker_core::stock_repair::clean_eg;

pub const NIKON_PACKAGE: &str = "This is Nikon's complete update file (Z_f_0301.bin). It only works for the SD card build. Here, choose nor-full-128m.bin from a backup, or eg2110_030100.bi.";
pub const BACKUP_PART: &str =
    "This is only one part of a backup. Choose nor-full-128m.bin from the same folder.";

/// The app cannot get Nikon's original out of a file, so the user has to provide it.
pub const MODEL_LOST: &str = "This backup holds an AF model that is not from zf-mods, and Nikon's original AF model cannot be restored from it.";
pub const NOT_REBUILT: &str = "Nikon's original C 3.01 could not be rebuilt from this file. It is damaged, belongs to another firmware version, or holds mods that changed too much.";
/// The camera's own update erases it. For a published version the app knows the right one.
pub const ERASED_CRC: &str = "This copy cannot be written as it is, because its checksum is missing.";
pub const UNPROVEN_MODEL: &str = "This file has no checksum, so nobody knows whether its AF model is complete. The app will not copy it.";
pub const HALF_SETTINGS: &str = "This backup was made after a write that did not finish, so its settings may be incomplete. Choose an earlier backup. If the camera already works normally, close the app, open it again and choose “The camera already works”.";
pub const UNCLEAR_SETTINGS: &str = "The date of this backup is unclear, so its settings may come from an unfinished write. Choose an earlier backup if there is one, or confirm to use it anyway.";
pub const DAMAGED: &str = "This file is damaged. It is neither Nikon's original C 3.01 (wrong SHA-256) nor a complete modded firmware (wrong checksum).";

const NOR_BYTES: u64 = 128 * 1024 * 1024;
const EG_START: u64 = 0x0016_0000;
const SNOR_BYTES: u64 = NOR_BYTES - 0x0598_0000;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct EgSource {
    pub path: PathBuf,
    pub expected: Option<String>,
    pub capture: Option<Capture>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Capture {
    raw: String,
    payload: Option<String>,
    pub trailer: Trailer,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Trailer {
    Valid,
    Missing,
    Erased,
    Stale,
    Mismatch,
}

impl Trailer {
    pub fn label(self) -> &'static str {
        match self {
            Self::Valid => "Valid CRC",
            Self::Missing => "Missing CRC",
            Self::Erased => "Erased CRC",
            Self::Stale => "Stale CRC",
            Self::Mismatch => "CRC mismatch",
        }
    }
}

#[derive(Debug)]
pub struct Snapshot {
    pub file: tempfile::TempPath,
    pub version: String,
    pub trailer: Trailer,
    pub member: String,
    /// The modded file that Nikon's original was rebuilt from.
    pub rebuilt_from: Option<Modded>,
    /// The modded firmware itself, if it holds AF models that are not from zf-mods.
    pub with_unknown: Option<tempfile::TempPath>,
}

/// How a modded file was recognised. An unmodified file must have Nikon's exact SHA-256 instead.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Modded {
    pub version: String,
    /// The zf-mods release with exactly this SHA-256. None: other mods, checked by their checksum.
    pub release: Option<&'static str>,
    /// AF models that are not from zf-mods. The user chooses what happens to them.
    pub unknown_models: Vec<String>,
    /// For one of them, Nikon's original could not be restored.
    pub model_lost: bool,
    /// The file has no checksum, so nothing proves its bytes.
    pub erased: bool,
}

impl Snapshot {
    /// Without Nikon's AF model there is no recovery to the original, and no other AF model fits.
    pub fn check_models(&self, keep: bool) -> Result<(), &'static str> {
        let Some(modded) = &self.rebuilt_from else {
            return Ok(());
        };
        if keep && modded.erased && !modded.unknown_models.is_empty() {
            Err(UNPROVEN_MODEL)
        } else if modded.model_lost && !keep {
            Err(MODEL_LOST)
        } else {
            Ok(())
        }
    }

    fn unknown_models(&self) -> &[String] {
        self.rebuilt_from.as_ref().map_or(&[], |m| &m.unknown_models)
    }

    /// The starting file for the builder. It decides about unknown AF models itself.
    pub fn build_source(&self) -> &Path {
        self.with_unknown.as_ref().unwrap_or(&self.file)
    }
}

#[derive(serde::Deserialize)]
struct Reference {
    #[serde(default)]
    build: String,
    member: String,
    previous_crc: Option<String>,
}

fn reference(payload: &str) -> Option<&'static Reference> {
    static REFS: std::sync::LazyLock<std::collections::HashMap<String, Reference>> =
        std::sync::LazyLock::new(|| {
            serde_json::from_str(include_str!("../../../embedded/sapp/eg-references.json"))
                .expect("bundled release references")
        });
    REFS.get(payload)
}

const ERASED: [u8; 2] = [0xff; 2];

/// The firmware in this EG or NOR file ends in an erased checksum.
pub fn checksum_erased(path: &Path) -> bool {
    let at = match fs::metadata(path).map(|m| m.len()) {
        Ok(len) if len == EG_SIZE_WITH_CRC as u64 => EG_PAYLOAD_SIZE as u64,
        Ok(NOR_BYTES) => EG_START + EG_PAYLOAD_SIZE as u64,
        _ => return false,
    };
    let mut stored = [0; 2];
    let read = |mut file: fs::File| {
        file.seek(SeekFrom::Start(at))?;
        file.read_exact(&mut stored)
    };
    fs::File::open(path).and_then(read).is_ok() && stored == ERASED
}

/// The time in the name of the session folder that holds `path`, as the helper wrote it.
pub fn session_stamp(path: &Path) -> Option<&str> {
    let folder = path.parent()?.file_name()?.to_str()?;
    let rest = ["zf-nor-backup-", "zf-recovery-", "INCOMPLETE-do-not-use-"]
        .iter()
        .find_map(|prefix| folder.strip_prefix(prefix))?;
    rest.get(..15).filter(|stamp| {
        stamp.bytes().enumerate().all(|(i, c)| if i == 8 { c == b'-' } else { c.is_ascii_digit() })
    })
}

fn bad_trailer(stored: &[u8], known: &Reference) -> Trailer {
    if stored.is_empty() {
        Trailer::Missing
    } else if stored == ERASED {
        Trailer::Erased
    } else if known
        .previous_crc
        .as_ref()
        .is_some_and(|v| u16::from_str_radix(v, 16).is_ok_and(|crc| crc.to_be_bytes() == stored))
    {
        Trailer::Stale
    } else {
        Trailer::Mismatch
    }
}

const NOT_FOR_RECOVERY: &str =
    "SHA256.json in this folder says that this file must not be flashed. Choose another file.";

/// What the SHA256.json beside a backup says about one file.
#[derive(Clone, Debug, serde::Deserialize)]
pub struct ManifestEntry {
    pub sha256: String,
    pub area: String,
    pub purpose: String,
    pub recovery: Vec<String>,
}

pub fn manifest_entry(path: &Path) -> Option<ManifestEntry> {
    let mut doc = receipt(&path.with_file_name("SHA256.json"))?;
    let name = path.file_name()?.to_str()?;
    serde_json::from_value(doc.get_mut("files")?.get_mut(name)?.take()).ok()
}

/// A copy that only this app uses, in the temp folder of the chosen folder.
fn private_copy(bytes: &[u8], suffix: &str) -> Result<tempfile::TempPath, &'static str> {
    let save = || -> Option<tempfile::TempPath> {
        let mut temp = tempfile::Builder::new()
            .prefix(crate::platform::TEMP_PREFIX)
            .suffix(suffix)
            .tempfile_in(crate::platform::temp_dir()?)
            .ok()?;
        temp.write_all(bytes).ok()?;
        temp.flush().ok()?;
        Some(temp.into_temp_path())
    };
    save().ok_or("Cannot save a temporary copy in the chosen folder.")
}

/// Settings and calibration of one camera, for the advanced recovery.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SnorSource {
    pub path: PathBuf,
    pub sha256: String,
}

impl SnorSource {
    fn bytes(path: &Path) -> Result<Vec<u8>, &'static str> {
        use zf_repacker_core::crypto::sha256_hex;
        let wrong = "Choose snor-user-0x05980000.bin or nor-full-128m.bin from a backup of this camera.";
        let size = fs::metadata(path).map_err(|_| "Cannot open the selected file.")?.len();
        if size != NOR_BYTES && size != SNOR_BYTES {
            return Err(wrong);
        }
        let mut raw = fs::read(path).map_err(|_| "Cannot open the selected file.")?;
        if let Some(entry) = manifest_entry(path) {
            if !entry.recovery.iter().any(|r| r == "snor") {
                return Err(NOT_FOR_RECOVERY);
            }
            if !entry.sha256.eq_ignore_ascii_case(&sha256_hex(&raw)) {
                return Err("The file does not match SHA256.json in the same folder. It is damaged or was changed.");
            }
        }
        raw.drain(..raw.len() - SNOR_BYTES as usize);
        raw.shrink_to_fit();
        let snor = raw;
        if snor.iter().all(|&b| b == 0 || b == 0xff) {
            return Err("This SNOR file is empty. Choose another backup.");
        }
        // Backups made before SHA256.json existed still have a receipt.
        let saved = receipt(&path.with_file_name("backup-receipt.json"))
            .and_then(|doc| hash(&doc["validation_round1"]["snor_user_sha256"]));
        let first = !path.file_name().is_some_and(|n| n == "nor-postverify-128m.bin");
        if first && saved.is_some_and(|s| s != sha256_hex(&snor)) {
            return Err("The file does not match the receipt of its backup. It is damaged or was changed.");
        }
        Ok(snor)
    }

    pub fn read(path: &Path) -> Result<Self, &'static str> {
        Ok(Self {
            path: path.into(),
            sha256: zf_repacker_core::crypto::sha256_hex(&Self::bytes(path)?),
        })
    }

    pub fn snapshot(&self) -> Result<tempfile::TempPath, &'static str> {
        let bytes = Self::bytes(&self.path)?;
        if zf_repacker_core::crypto::sha256_hex(&bytes) != self.sha256 {
            return Err("The SNOR file changed. Choose it again.");
        }
        private_copy(&bytes, ".snor.bin")
    }
}

/// A finished backup of the connected camera. Writing is locked without one.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BackupInfo {
    pub dir: PathBuf,
    pub version: Option<String>,
    pub stock: bool,
}

impl BackupInfo {
    /// The mods are built for this firmware. A backup alone works with any version.
    pub fn takes_mods(&self) -> bool {
        self.version.as_deref().is_none_or(|v| v.starts_with("03.01."))
    }
}

/// Read every saved file again and compare it with the receipt and with the
/// full copy. This does not trust the helper that wrote them.
pub fn check_backup(report: &Value, folder: &Path) -> Result<BackupInfo, &'static str> {
    use zf_repacker_core::crypto::{sha256_file, sha256_file_and_parts};
    let bad = "The backup files did not pass the check. Back up again.";
    let dir = PathBuf::from(report["backup_dir"].as_str().ok_or(bad)?);
    let val = &report["validation_round1"];
    if dir.parent().and_then(|p| p.canonicalize().ok()) != folder.canonicalize().ok()
        || receipt(&dir.join("backup-receipt.json")).as_ref() != Some(report)
        || report["passed"] != true
        || val["passed"] != true
        || val["backup_capture_verified"] != true
        || val["snor_user_non_blank"] != true
    {
        return Err(bad);
    }
    let boot = 0..EG_START;
    let eg = EG_START..EG_START + EG_SIZE_WITH_CRC as u64;
    let snor = NOR_BYTES - SNOR_BYTES..NOR_BYTES;
    let (size, full, parts) =
        sha256_file_and_parts(&dir.join("nor-full-128m.bin"), &[boot, eg, snor]).map_err(|_| bad)?;
    // The list beside the files must name the same bytes.
    let listed = |name: &str, sha: &str| {
        manifest_entry(&dir.join(name)).is_some_and(|e| e.sha256.eq_ignore_ascii_case(sha))
    };
    if size != NOR_BYTES
        || !listed("nor-full-128m.bin", &full)
        || Some(full) != hash(&val["full_nor_sha256"])
    {
        return Err(bad);
    }
    for ((name, key), part) in [
        ("nor-bootloader-0x00000000.bin", "bootloader_sha256"),
        ("eg-live-before.bin", "eg_full_sha256"),
        ("snor-user-0x05980000.bin", "snor_user_sha256"),
    ]
    .into_iter()
    .zip(parts)
    {
        let (_, sha) = sha256_file(&dir.join(name)).map_err(|_| bad)?;
        if sha != part || !listed(name, &sha) || Some(sha) != hash(&val[key]) {
            return Err(bad);
        }
    }
    if val["eg_valid"] != true {
        return Err("The saved firmware (EG) is not valid. The files are kept, but they cannot open Build / Flash. Check that the camera really works, then back up again.");
    }
    Ok(BackupInfo {
        dir,
        version: val["eg_found_version"].as_str().map(str::to_owned),
        stock: val["eg_is_stock_c301"] == true,
    })
}

/// Accept the comparison only if it covered the whole camera and its hash is
/// the hash of the file that is on the disk now.
pub fn check_verification(report: &Value, dir: &Path) -> Result<(), &'static str> {
    let bad = "The backup does not match the camera. Back up again.";
    let file = dir.join("nor-full-128m.bin");
    let (_, now) = zf_repacker_core::crypto::sha256_file(&file).map_err(|_| bad)?;
    if report["identical"] != true
        || report["bytes_compared"].as_u64() != Some(NOR_BYTES)
        || hash(&report["second_read_sha256"]).as_deref() != Some(now.as_str())
        || receipt(&dir.join("backup-validation.json")).as_ref() != Some(report)
    {
        return Err(bad);
    }
    Ok(())
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct FlashPlan {
    pub tty: String,
    pub folder: PathBuf,
    /// The compared backup this write relies on. Only a recovery has none.
    pub backup: Option<PathBuf>,
    pub source: EgSource,
    /// Settings and calibration to restore as well. Only the advanced recovery sets this.
    pub snor: Option<SnorSource>,
    /// Version, banks, AF models and Wi-Fi region. Only a regular build has them.
    pub build: Option<(String, String, String, Option<String>)>,
    /// Leave AF models that are not from zf-mods as they are.
    pub keep_unknown_models: bool,
    /// Recovery: the backup file whose receipt proves that this firmware was on a camera.
    pub record: Option<PathBuf>,
}

const EG_UNITS: u64 = 1208;

impl FlashPlan {
    /// Number of 64 KiB blocks this write may touch at most.
    pub fn total_units(&self) -> u64 {
        EG_UNITS + if self.snor.is_some() { SNOR_BYTES / 65536 } else { 0 }
    }
}

#[derive(Clone, Debug)]
pub struct CheckedWrite {
    pub target: EgSource,
    pub units: u64,
    /// How many of `units` are settings blocks. None if only the firmware is written.
    pub snor_units: Option<u64>,
    pub version: String,
    pub trailer: Trailer,
    /// Changed places and hooks that the builder checked together with the code around them.
    pub build_check: Option<(u64, u64)>,
    /// AF models in the starting file that are not from zf-mods.
    pub unknown_models: Vec<String>,
}

#[derive(Clone, Debug)]
pub enum Review {
    Format(PathBuf, CardFormat),
    Stage(PathBuf),
    Write,
}

fn sized(path: &Path, size: u64) -> bool {
    path.symlink_metadata()
        .is_ok_and(|m| m.is_file() && m.len() == size)
}

fn hash(value: &Value) -> Option<String> {
    let s = value.as_str()?;
    (s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit())).then(|| s.to_ascii_lowercase())
}

fn receipt(path: &Path) -> Option<Value> {
    let file = fs::File::open(path).ok()?;
    serde_json::from_reader(file.take(1024 * 1024)).ok()
}

// A matching receipt binds an image to its original bytes, but cannot establish
// that those bytes are a good firmware release. Apply this to manual picks too.
fn capture_result(path: &Path) -> Result<Option<Value>, &'static str> {
    let (receipt_name, key, passed) = match path.file_name().and_then(|v| v.to_str()) {
        Some("eg-live-before.bin" | "nor-full-128m.bin") => {
            ("backup-receipt.json", "validation_round1", "passed")
        }
        Some("eg-live-after.bin" | "nor-postverify-128m.bin") => (
            "post-flash-validation-receipt.json",
            "validation_round2",
            "all_checks_passed",
        ),
        _ => return Ok(None),
    };
    let file = path.with_file_name(receipt_name);
    let changed = "EG differs from the receipt or preflight. Choose it again.";
    if !file.try_exists().map_err(|_| changed)? {
        return Ok(None);
    }
    let mut doc = receipt(&file).ok_or(changed)?;
    if doc["passed"] == false
        || doc[key][passed] != true
        || doc[key]["passed"] == false
        || doc[key]["backup_capture_verified"] == false
        || doc[key]["hw_anchor_checks"]
            .as_array()
            .is_some_and(|a| a.iter().any(|v| v["match"] != true))
        || hash(&doc[key]["eg_full_sha256"]).is_none()
        || (!doc[key]["eg_payload_sha256"].is_null()
            && hash(&doc[key]["eg_payload_sha256"]).is_none())
    {
        return Err(changed);
    }
    Ok(Some(doc[key].take()))
}

// Use session-local names even if a receipt contains old absolute paths.
// Older sessions can provide an EG without containing a separate SNOR file.
pub fn backup_images(root: &Path) -> Vec<EgSource> {
    let Ok(entries) = fs::read_dir(root) else {
        return Vec::new();
    };
    let mut dirs: Vec<_> = entries
        .flatten()
        .filter(|e| {
            e.file_type().is_ok_and(|t| t.is_dir())
                && e.file_name()
                    .to_string_lossy()
                    .starts_with("zf-nor-backup-")
        })
        .map(|e| e.path())
        .collect();
    dirs.sort();
    let mut images = Vec::new();
    for dir in dirs.into_iter().rev() {
        for eg in ["eg-live-before.bin", "eg-live-after.bin"] {
            let path = dir.join(eg);
            if !sized(&path, EG_SIZE_WITH_CRC as u64) {
                continue;
            }
            let Ok(Some(result)) = capture_result(&path) else {
                continue;
            };
            let Some(raw) = hash(&result["eg_full_sha256"]) else {
                continue;
            };
            let payload = hash(&result["eg_payload_sha256"]);
            // Receipt fields are hints for the picker. Snapshot hashes the bytes again.
            let (expected, trailer) = match result["eg_crc16_ok"].as_bool() {
                Some(true) => (Some(raw.clone()), Trailer::Valid),
                Some(false) => {
                    let mut stored = [0; 2];
                    if fs::File::open(&path)
                        .and_then(|mut f| {
                            f.seek(SeekFrom::End(-2))?;
                            f.read_exact(&mut stored)
                        })
                        .is_err()
                    {
                        continue;
                    }
                    match payload.as_deref().and_then(reference) {
                        Some(known) => (Some(known.member.clone()), bad_trailer(&stored, known)),
                        // Nikon's original can still be rebuilt from it.
                        None if stored == ERASED => (None, Trailer::Erased),
                        None => continue,
                    }
                }
                None => continue,
            };
            images.push(EgSource {
                path,
                expected,
                capture: Some(Capture {
                    raw,
                    payload,
                    trailer,
                }),
            });
        }
    }
    // A regular EG that the user put into the folder has no receipt. Its hash is checked when it is chosen.
    images.extend(loose_stock(root));
    images
}

pub fn stock_image(images: &[EgSource]) -> Option<&EgSource> {
    images
        .iter()
        .find(|s| s.expected.as_deref() == Some(STOCK_EG_SHA256))
}

/// List the saved sessions, without stock images whose bytes no longer match.
/// A damaged newest backup must not hide an older good one.
pub fn scan_backups(root: &Path) -> Vec<EgSource> {
    let mut images = backup_images(root);
    while let Some(i) = images.iter().position(|s| {
        s.capture.is_some() && s.expected.as_deref() == Some(STOCK_EG_SHA256)
    }) {
        if payload_hash(&images[i].path).as_deref() == Some(STOCK_EG_PAYLOAD_SHA256) {
            break;
        }
        images.remove(i);
    }
    images
}

fn payload_hash(path: &Path) -> Option<String> {
    let mut bytes = vec![0; EG_PAYLOAD_SIZE];
    fs::File::open(path).ok()?.read_exact(&mut bytes).ok()?;
    Some(zf_repacker_core::crypto::sha256_hex(&bytes))
}

fn loose_stock(root: &Path) -> Option<EgSource> {
    ["eg2110_030100.bi", "stock-eg.bin", "stock-eg-payload.bin"]
        .into_iter()
        .map(|name| root.join(name))
        .find(|p| sized(p, EG_SIZE_WITH_CRC as u64) || sized(p, EG_PAYLOAD_SIZE as u64))
        .map(EgSource::stock)
}

impl EgSource {
    /// Nikon's original C 3.01. The file may also hold a zf-mods version of it:
    /// `snapshot` then rebuilds the original and proves it by its SHA-256.
    pub fn stock(path: PathBuf) -> Self {
        Self {
            path,
            expected: Some(STOCK_EG_SHA256.into()),
            capture: None,
        }
    }

    /// A backup receipt beside the file proves that it was read from a camera.
    pub fn read_from_camera(&self) -> bool {
        matches!(capture_result(&self.path), Ok(Some(_)))
    }

    // The worker owns the private snapshot until the helper exits. A source
    // replaced during the camera backup cannot change the reviewed write.
    pub fn snapshot(&self) -> Result<Snapshot, &'static str> {
        if manifest_entry(&self.path).is_some_and(|e| !e.recovery.iter().any(|r| r == "eg")) {
            return Err(NOT_FOR_RECOVERY);
        }
        let mut file = fs::File::open(&self.path).map_err(|_| "Cannot open the selected EG.")?;
        let metadata = file
            .metadata()
            .map_err(|_| "Cannot open the selected EG.")?;
        let len = metadata.len();
        if len == PACKAGE_SIZE as u64 {
            return Err(NIKON_PACKAGE);
        }
        if len == SNOR_BYTES || len == EG_START {
            return Err(BACKUP_PART);
        }
        if !metadata.is_file()
            || ![EG_PAYLOAD_SIZE as u64, EG_SIZE_WITH_CRC as u64, NOR_BYTES].contains(&len)
        {
            return Err("Choose a Zf EG or a 128 MiB NOR backup.");
        }
        let mut read = || {
            let start = if len == NOR_BYTES { EG_START } else { 0 };
            let mut bytes = vec![0; (len as usize).min(EG_SIZE_WITH_CRC)];
            file.seek(SeekFrom::Start(start))
                .and_then(|_| file.read_exact(&mut bytes))
                .map_err(|_| "Cannot open the selected EG.")?;
            Ok::<_, &'static str>(bytes)
        };
        let mut bytes = read()?;
        let info = inspect_eg_bytes(&bytes).map_err(|_| "Invalid Zf EG image.")?;
        let changed = "EG differs from the receipt or preflight. Choose it again.";
        let record = capture_result(&self.path)?;
        if let Some(result) = &record {
            if !info.has_crc
                || hash(&result["eg_full_sha256"]).as_ref() != Some(&info.sha256_with_crc)
                || hash(&result["eg_payload_sha256"]).is_some_and(|p| p != info.payload_sha256)
            {
                return Err(changed);
            }
        }
        if self.capture.as_ref().is_some_and(|c| {
            c.raw != info.sha256_with_crc
                || c.payload
                    .as_ref()
                    .is_some_and(|p| *p != info.payload_sha256)
        }) {
            return Err(changed);
        }
        if self.expected.as_deref() == Some(STOCK_EG_SHA256)
            && self.capture.is_none()
            && info.payload_sha256 != STOCK_EG_PAYLOAD_SHA256
        {
            let known = reference(&info.payload_sha256);
            // The camera's own full write leaves the checksum erased, or keeps an older one. With the
            // app's record, this is what the camera holds. Any other wrong checksum means damage.
            let erased = bytes[EG_PAYLOAD_SIZE..] == ERASED;
            if known.is_none() && info.has_crc && !info.crc16_ok && !erased && record.is_none() {
                return Err(DAMAGED);
            }
            // The mods may show any version number. The SHA-256 of the result decides.
            let mut clean = clean_eg(bytes).map_err(|_| NOT_REBUILT)?;
            let member = zf_repacker_core::crypto::sha256_hex(&clean.eg);
            let file = private_copy(&clean.eg, ".eg.bin")?;
            clean.eg = Vec::new();
            let model_lost = clean.unknown.iter().any(|model| !model.restored);
            if !model_lost && member != STOCK_EG_SHA256 {
                return Err(NOT_REBUILT);
            }
            let with_unknown = if clean.unknown.is_empty() {
                None
            } else {
                // The modded firmware again. It must still be the one that was checked.
                let bytes = read()?;
                if inspect_eg_bytes(&bytes).map_or(true, |now| now.sha256_with_crc != info.sha256_with_crc) {
                    return Err(changed);
                }
                Some(private_copy(&bytes, ".modded-eg.bin")?)
            };
            return Ok(Snapshot {
                file,
                with_unknown,
                version: "03.01.00".into(),
                trailer: Trailer::Valid,
                member,
                rebuilt_from: Some(Modded {
                    version: info.coherent_version.unwrap_or_else(|| "?".into()),
                    // Unpublished builds have no version tag.
                    release: known.map(|r| r.build.as_str()).filter(|tag| tag.starts_with('v')),
                    model_lost,
                    erased,
                    unknown_models: clean.unknown.into_iter().map(|model| model.name).collect(),
                }),
            });
        }
        let version = info
            .coherent_version
            .filter(|v| v.starts_with("03.01."))
            .ok_or("Expected matching Zf 03.01.xx versions.")?;
        let known = reference(&info.payload_sha256);
        let erased = bytes[EG_PAYLOAD_SIZE..] == ERASED;
        let (trailer, member) = if info.has_crc && info.crc16_ok {
            (Trailer::Valid, info.sha256_with_crc)
        } else {
            let release = known.ok_or(if erased {
                ERASED_CRC
            } else {
                "CRC missing or invalid. Unknown payload. Recovery blocked."
            })?;
            let trailer = bad_trailer(&bytes[EG_PAYLOAD_SIZE..], release);
            bytes.truncate(EG_PAYLOAD_SIZE);
            bytes.extend_from_slice(&crc16_xmodem(&bytes).to_be_bytes());
            let sealed = inspect_eg_bytes(&bytes).map_err(|_| "Invalid Zf EG image.")?;
            if !sealed.crc16_ok {
                return Err("EG checksum failed. Choose another backup.");
            }
            (trailer, sealed.sha256_with_crc)
        };
        if self.expected.as_deref() == Some(STOCK_EG_SHA256) && member != STOCK_EG_SHA256 {
            return Err("This is not a stock C 3.01 EG. Choose a stock EG or NOR backup.");
        }
        if known.is_some_and(|r| r.member != member)
            || self.expected.as_ref().is_some_and(|v| *v != member)
        {
            return Err(changed);
        }
        let file = private_copy(&bytes, ".eg.bin")?;
        Ok(Snapshot {
            file,
            version,
            trailer,
            member,
            rebuilt_from: None,
            with_unknown: None,
        })
    }
}

pub fn check_probe(report: &Value, tty: &str) -> Result<(), &'static str> {
    let report_tty = report["tty"]
        .as_str()
        .map(crate::platform::normalize_tty);
    let expected_tty = crate::platform::normalize_tty(tty);
    if report_tty.as_deref() != Some(expected_tty.as_str())
        || !matches!(report["model"].as_str(), Some("Zf" | "ZF" | "M4"))
        || report["poisoned"] == true
        || report["supports_nor_pull"] != true
    {
        return Err("Probe failed or backup unavailable. Check the port and SAPP version.");
    }
    Ok(())
}

pub fn check_preflight(
    plan: &FlashPlan,
    report: &Value,
    snapshot: &Snapshot,
) -> Result<CheckedWrite, &'static str> {
    let invalid = "Incomplete preflight. Check the backup and transfer log.";
    if report["applied"] != false
        || !matches!(report["protocol"].as_str(), Some("sap1" | "rev43-usb-shell"))
    {
        return Err(invalid);
    }
    let units = report["units_to_write"]
        .as_u64()
        .filter(|&n| n <= plan.total_units())
        .ok_or(invalid)?;
    if hash(&report["target_snor_sha256"]) != plan.snor.as_ref().map(|s| s.sha256.clone())
        || plan.snor.is_some() && (plan.build.is_some() || plan.backup.is_some())
    {
        return Err(invalid);
    }
    let snor_units = report["snor_units_to_write"].as_u64();
    if plan.snor.is_some() != snor_units.is_some() || snor_units.is_some_and(|n| n > units) {
        return Err(invalid);
    }
    let backup = &report["backup"];
    let dir = PathBuf::from(backup["backup_dir"].as_str().ok_or(invalid)?);
    if dir.parent().and_then(|p| p.canonicalize().ok())
        != Some(plan.folder.canonicalize().map_err(|_| invalid)?)
    {
        return Err(invalid);
    }
    let name = dir.file_name().unwrap_or_default().to_string_lossy();
    let val = &backup["validation_round1"];
    let ready = match &plan.backup {
        Some(saved) => {
            name.starts_with("zf-nor-backup-")
                && dir.canonicalize().ok() == saved.canonicalize().ok()
                && backup["passed"] == true
                && val["passed"] == true
                && val["backup_capture_verified"] == true
                && val["snor_user_non_blank"] == true
                && sized(&dir.join("nor-full-128m.bin"), NOR_BYTES)
                && sized(&dir.join("snor-user-0x05980000.bin"), SNOR_BYTES)
                && receipt(&dir.join("backup-receipt.json")).as_ref() == Some(backup)
        }
        // A recovery only reads the camera. Mods can never take this way.
        None => {
            plan.build.is_none()
                && name.starts_with("zf-recovery-")
                && backup["recovery_read"] == true
                && sized(&dir.join("camera-before-recovery-UNVERIFIED.bin"), NOR_BYTES)
                && receipt(&dir.join("recovery-read.json")).as_ref() == Some(backup)
        }
    };
    if !ready {
        return Err(invalid);
    }
    let expected = hash(&report["target_eg_full_sha256"]).ok_or(invalid)?;
    let mut build_check = None;
    let (path, version) = if let Some((v, banks, af, wifi)) = &plan.build {
        let built = &report["build"];
        let count = |name: &str| built["check"][name].as_u64().filter(|n| *n > 0).ok_or(invalid);
        build_check = Some((count("places")?, count("hooks")?));
        let path = dir.join(format!("target-zf-mods-{v}.eg.bin"));
        let mut selected: Vec<String> =
            serde_json::from_value(built["selected_optional_banks"].clone())
                .map_err(|_| invalid)?;
        selected.sort();
        let csv = if selected.is_empty() {
            "minimum".into()
        } else {
            selected.join(",")
        };
        let requested_af =
            zf_repacker_core::modlib::AfModelSelection::parse_overrides(af).map_err(|_| invalid)?;
        let output_path_matches = built["output_eg_path"].as_str().map(Path::new).is_some_and(|p| {
            p == path.as_path()
                || (p.canonicalize().ok().is_some()
                    && p.canonicalize().ok() == path.canonicalize().ok())
        });
        let unknown = snapshot.unknown_models();
        let library = zf_repacker_core::modlib::embedded_library_info().map_err(|_| invalid)?;
        if snapshot.check_models(plan.keep_unknown_models).is_err()
            || (built["unrestored_models"] == serde_json::json!([])) != (snapshot.member == STOCK_EG_SHA256)
            || built["unknown_models"] != serde_json::json!(unknown)
            || built["unknown_models_kept"] != (plan.keep_unknown_models && !unknown.is_empty())
            || built["library_tag"] != library.tag
            || built["af_selection"] != serde_json::to_value(requested_af).map_err(|_| invalid)?
            || built["wifi_region"] != serde_json::json!(wifi)
            || &csv != banks
            || built["target_version"].as_str() != Some(v)
            || hash(&built["eg_full_sha256"]).as_ref() != Some(&expected)
            || !output_path_matches
            || !sized(&path, EG_SIZE_WITH_CRC as u64)
        {
            return Err(invalid);
        }
        (path, v.clone())
    } else {
        if snapshot.member != expected {
            return Err(invalid);
        }
        (plan.source.path.clone(), snapshot.version.clone())
    };
    if !path.is_file() {
        return Err(invalid);
    }
    Ok(CheckedWrite {
        target: EgSource {
            path,
            expected: Some(expected),
            capture: if plan.build.is_none() {
                plan.source.capture.clone()
            } else {
                None
            },
        },
        units,
        snor_units,
        version,
        trailer: if plan.build.is_some() {
            Trailer::Valid
        } else {
            snapshot.trailer
        },
        build_check,
        unknown_models: snapshot.unknown_models().to_vec(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn a_damaged_list_of_files_is_no_entry() {
        let folder = tempfile::tempdir().unwrap();
        for text in [r#"{"files":[]}"#, r#"{"files":{"x.bin":[]}}"#, "[]", "{}", "1"] {
            std::fs::write(folder.path().join("SHA256.json"), text).unwrap();
            assert!(manifest_entry(&folder.path().join("x.bin")).is_none(), "{text}");
        }
    }

    #[test]
    fn parts_of_a_file_are_hashed_in_one_read() {
        let data: Vec<u8> = (0..5_000_000u32).map(|n| (n % 251) as u8).collect();
        let file = tempfile::NamedTempFile::new().unwrap();
        std::fs::write(file.path(), &data).unwrap();
        // Inside a chunk, over the edges of several, touching, overlapping, empty, and behind the end.
        let parts = [3..9, 0..1_048_576, 1_048_576..1_048_577, 1_000_000..4_999_999, 7..7, 4_999_999..9_000_000];
        let (size, all, found) = zf_repacker_core::crypto::sha256_file_and_parts(file.path(), &parts).unwrap();
        assert_eq!((size, all), (5_000_000, zf_repacker_core::crypto::sha256_hex(&data)));
        for (part, sha) in parts.iter().zip(found) {
            let end = part.end.min(size) as usize;
            assert_eq!(sha, zf_repacker_core::crypto::sha256_hex(&data[part.start as usize..end]), "{part:?}");
        }
    }

    #[test]
    fn probe_needs_the_selected_camera_and_readback() {
        let mut probe = json!({"model":"Zf","tty":"test","supports_nor_pull":true});
        assert!(check_probe(&probe, "test").is_ok());
        assert!(check_probe(&probe, "other").is_err());
        probe["supports_nor_pull"] = json!(false);
        assert!(check_probe(&probe, "test").is_err());
    }

    #[test]
    fn only_readable_passed_session_images_are_listed() {
        let temp = tempfile::tempdir().unwrap();
        let dir = temp.path().join("zf-nor-backup-test");
        fs::create_dir(&dir).unwrap();
        let path = dir.join("eg-live-before.bin");
        fs::File::create(&path)
            .unwrap()
            .set_len(EG_SIZE_WITH_CRC as u64)
            .unwrap();
        let receipt = dir.join("backup-receipt.json");
        fs::write(&receipt, br#"{"eg_is_stock_c301": true}"#).unwrap();
        assert!(backup_images(temp.path()).is_empty());
        let mut doc = json!({"passed":true,"validation_round1":{"passed":true,"eg_crc16_ok":false,"eg_full_sha256":STOCK_EG_SHA256}});
        fs::write(&receipt, doc.to_string()).unwrap();
        assert!(backup_images(temp.path()).is_empty());
        doc["validation_round1"]["eg_crc16_ok"] = json!(true);
        fs::write(&receipt, doc.to_string()).unwrap();
        let images = backup_images(temp.path());
        assert_eq!(stock_image(&images).unwrap().path, path);
        fs::rename(&path, dir.join("eg-live-after.bin")).unwrap();
        let post = json!({"validation_round2":{"all_checks_passed":true,"eg_crc16_ok":true,"eg_full_sha256":"a".repeat(64)}});
        fs::write(
            dir.join("post-flash-validation-receipt.json"),
            post.to_string(),
        )
        .unwrap();
        let images = backup_images(temp.path());
        assert!(stock_image(&images).is_none());
        assert_eq!(images.len(), 1);
        assert!(images[0].path.ends_with("eg-live-after.bin"));
    }

    #[test]
    fn a_check_without_a_backup_fails_closed() {
        let d = tempfile::tempdir().unwrap();
        let plan = FlashPlan {
            tty: "test".into(),
            folder: d.path().into(),
            backup: Some(d.path().join("zf-nor-backup-test")),
            source: EgSource {
                path: d.path().join("selected.bin"),
                expected: None,
                capture: None,
            },
            snor: None,
            build: None,
            keep_unknown_models: false,
            record: None,
        };
        let snapshot = Snapshot {
            file: tempfile::NamedTempFile::new().unwrap().into_temp_path(),
            version: String::new(),
            trailer: Trailer::Valid,
            member: String::new(),
            rebuilt_from: None,
            with_unknown: None,
        };
        let result = json!({"protocol":"sap1","units_to_write":1208,"applied":false,
            "target_eg_full_sha256":"b".repeat(64)});
        assert!(check_preflight(&plan, &result, &snapshot).is_err());
    }

    #[test]
    fn nor_recovery_extracts_only_eg_and_refuses_corrupt_crc() {
        use zf_repacker_core::{constants::VERSION_SITES, crypto::crc16_xmodem};
        let d = tempfile::tempdir().unwrap();
        let path = d.path().join("nor.bin");
        let mut raw = vec![0; EG_PAYLOAD_SIZE];
        for v in VERSION_SITES {
            raw[v.offset..v.offset + 12].copy_from_slice(b"Ver.03.01.02");
        }
        let crc = crc16_xmodem(&raw).to_be_bytes();
        let mut f = fs::File::create(&path).unwrap();
        f.set_len(NOR_BYTES).unwrap();
        f.seek(SeekFrom::Start(EG_START)).unwrap();
        f.write_all(&raw).unwrap();
        f.write_all(&crc).unwrap();
        let source = EgSource {
            path,
            expected: None,
            capture: None,
        };
        let Snapshot {
            file: copy,
            version,
            trailer,
            ..
        } = source.snapshot().unwrap();
        assert_eq!(version, "03.01.02");
        assert_eq!(trailer, Trailer::Valid);
        assert_eq!(
            fs::metadata(&copy).unwrap().len(),
            EG_SIZE_WITH_CRC as u64
        );
        f.seek(SeekFrom::Current(-1)).unwrap();
        f.write_all(&[crc[1] ^ 1]).unwrap();
        assert_eq!(
            source.snapshot().unwrap_err(),
            "CRC missing or invalid. Unknown payload. Recovery blocked."
        );
    }

    #[test]
    fn the_af_model_of_an_erased_file_is_never_kept() {
        let snapshot = |erased| Snapshot {
            file: tempfile::NamedTempFile::new().unwrap().into_temp_path(),
            with_unknown: None,
            version: "03.01.00".into(),
            trailer: Trailer::Valid,
            member: STOCK_EG_SHA256.into(),
            rebuilt_from: Some(Modded {
                version: "?".into(),
                release: None,
                model_lost: false,
                erased,
                unknown_models: vec!["Bird".into()],
            }),
        };
        assert!(snapshot(false).check_models(true).is_ok());
        assert!(snapshot(true).check_models(false).is_ok());
        assert_eq!(snapshot(true).check_models(true), Err(UNPROVEN_MODEL));
    }

    #[test]
    fn wrong_file_types_are_named() {
        let temp = tempfile::tempdir().unwrap();
        for (size, reason) in [
            (PACKAGE_SIZE as u64, NIKON_PACKAGE),
            (SNOR_BYTES, BACKUP_PART),
            (EG_START, BACKUP_PART),
            (1234, "Choose a Zf EG or a 128 MiB NOR backup."),
        ] {
            let path = temp.path().join(size.to_string());
            fs::File::create(&path).unwrap().set_len(size).unwrap();
            assert_eq!(EgSource::stock(path).snapshot().unwrap_err(), reason);
        }
    }

    #[test]
    fn snor_files_are_checked_against_the_list_beside_them() {
        use zf_repacker_core::crypto::sha256_hex;
        let temp = tempfile::tempdir().unwrap();
        let path = temp.path().join("snor-user-0x05980000.bin");
        let mut raw = vec![0u8; SNOR_BYTES as usize];
        fs::write(&path, &raw).unwrap();
        assert!(SnorSource::read(&path).unwrap_err().contains("empty"));
        raw[9] = 7;
        fs::write(&path, &raw).unwrap();
        let list = |sha: &str, recovery: &[&str]| {
            let entry = json!({"sha256": sha, "area": "SNOR", "purpose": "", "recovery": recovery});
            fs::write(
                temp.path().join("SHA256.json"),
                json!({"files": {"snor-user-0x05980000.bin": entry}}).to_string(),
            )
            .unwrap();
        };
        list(&sha256_hex(&raw), &["snor"]);
        let source = SnorSource::read(&path).unwrap();
        assert_eq!(fs::read(source.snapshot().unwrap()).unwrap(), raw);
        list(&sha256_hex(&raw), &[]);
        assert_eq!(SnorSource::read(&path).unwrap_err(), NOT_FOR_RECOVERY);
        list(&"0".repeat(64), &["snor"]);
        assert!(source.snapshot().unwrap_err().contains("does not match SHA256.json"));
        fs::remove_file(temp.path().join("SHA256.json")).unwrap();
        raw[9] = 8;
        fs::write(&path, &raw).unwrap();
        assert!(source.snapshot().unwrap_err().contains("changed"));
        fs::write(&path, b"short").unwrap();
        assert!(SnorSource::read(&path).is_err());
    }

    #[test]
    fn a_damaged_stock_session_does_not_hide_other_stock_files() {
        let temp = tempfile::tempdir().unwrap();
        let dir = temp.path().join("zf-nor-backup-20260102-000000");
        fs::create_dir(&dir).unwrap();
        let size = |p: &Path| fs::File::create(p).unwrap().set_len(EG_SIZE_WITH_CRC as u64);
        size(&dir.join("eg-live-before.bin")).unwrap();
        fs::write(
            dir.join("backup-receipt.json"),
            json!({"passed":true,"validation_round1":{"passed":true,"eg_crc16_ok":true,
                "eg_full_sha256":STOCK_EG_SHA256}})
            .to_string(),
        )
        .unwrap();
        assert!(stock_image(&backup_images(temp.path())).is_some());
        assert!(scan_backups(temp.path()).is_empty());
        let loose = temp.path().join("eg2110_030100.bi");
        size(&loose).unwrap();
        assert_eq!(stock_image(&scan_backups(temp.path())).unwrap().path, loose);
    }

    #[test]
    fn anchors_cannot_authorize_sealing_an_unknown_payload() {
        use zf_repacker_core::{constants::VERSION_SITES, crypto::sha256_hex};

        let temp = tempfile::tempdir().unwrap();
        let dir = temp.path().join("zf-nor-backup-20261220-120712");
        fs::create_dir(&dir).unwrap();
        let mut payload = vec![0u8; EG_PAYLOAD_SIZE];
        for v in VERSION_SITES {
            payload[v.offset..v.offset + 12].copy_from_slice(b"Ver.03.01.02");
        }
        let payload_sha = sha256_hex(&payload);
        let eg_path = dir.join("eg-live-before.bin");
        let mut raw_with_ffff = payload;
        raw_with_ffff.extend_from_slice(&[0xFF, 0xFF]);
        fs::write(&eg_path, &raw_with_ffff).unwrap();

        let receipt = json!({
            "passed": true,
            "validation_round1": {
                "passed": true,
                "eg_crc16_ok": false,
                "eg_crc16_trailer_status": "erased_ffff",
                "eg_payload_sha256": payload_sha,
                "eg_full_sha256": sha256_hex(&raw_with_ffff),
                "hw_anchor_checks": [{"name": "eg_unit_1229", "match": true}],
                "hw_anchors_verified": true
            }
        });
        fs::write(dir.join("backup-receipt.json"), receipt.to_string()).unwrap();

        // It is listed, because Nikon's original may be rebuilt from it.
        let images = backup_images(temp.path());
        assert_eq!(images[0].snapshot().unwrap_err(), ERASED_CRC);
        assert!(images[0].expected.is_none() && images.len() == 1);
        let source = EgSource {
            path: eg_path.clone(),
            expected: None,
            capture: None,
        };
        assert!(source.snapshot().is_err());
        fs::remove_file(dir.join("backup-receipt.json")).unwrap();
        fs::write(&eg_path, &raw_with_ffff[..EG_PAYLOAD_SIZE]).unwrap();
        assert!(source.snapshot().is_err());
    }

    #[test]
    #[ignore = "requires local camera captures in ZF_AUDIT_BACKUPS"]
    fn audited_captures_recover_without_modifying_originals() {
        use zf_repacker_core::crypto::sha256_hex;
        let root = PathBuf::from(std::env::var_os("ZF_AUDIT_BACKUPS").unwrap());
        let images = backup_images(&root);
        for (stamp, trailer, crc) in [
            ("20261220-120712", Trailer::Erased, 0x711c_u16),
            ("20261221-165646", Trailer::Stale, 0xc325_u16),
        ] {
            let dir = root.join(format!("zf-nor-backup-{stamp}"));
            let source = images
                .iter()
                .find(|s| s.path == dir.join("eg-live-before.bin"))
                .unwrap();
            assert_eq!(source.capture.as_ref().unwrap().trailer, trailer);
            let original = fs::read(&source.path).unwrap();
            let snap = source.snapshot().unwrap();
            let sealed = fs::read(&snap.file).unwrap();
            assert_eq!(snap.trailer, trailer);
            assert_eq!(&sealed[..EG_PAYLOAD_SIZE], &original[..EG_PAYLOAD_SIZE]);
            assert_eq!(&sealed[EG_PAYLOAD_SIZE..], &crc.to_be_bytes());
            assert_eq!(crc16_xmodem(&sealed), 0);
            assert_eq!(sha256_hex(&sealed), snap.member);
            assert_eq!(fs::read(&source.path).unwrap(), original);
            for path in [dir.join("nor-full-128m.bin"), source.path.clone()] {
                let manual = EgSource {
                    path,
                    expected: Some(snap.member.clone()),
                    capture: None,
                };
                assert_eq!(manual.snapshot().unwrap().member, snap.member);
            }
        }
    }
}
