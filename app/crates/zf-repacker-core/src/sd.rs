use std::fs::{self, File, OpenOptions};
use std::io::{BufReader, BufWriter, Read, Write};
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use crate::classify::utc_timestamp_compact;
use crate::constants::{
    AUTH_STATUS, BODY_OFFSET, HEADER_DIGEST_END, HEADER_DIGEST_START, HEADER_TAIL_END,
    HEADER_TAIL_START, MODEL_NAME, PACKAGE_MAGIC, PACKAGE_SIZE, STOCK_PACKAGE_SHA256, TARGET_ID,
};
use crate::crypto::{lcg_tail, sha256_file, sha256_file_with_progress};
use crate::error::RepackError;
use crate::repack::check_header_reversed_32b;

pub const SD_STAGING_RECEIPT_SCHEMA: &str = "zf-fw-repacker.sd-stage/v1";
pub const TARGET_SD_FILENAME: &str = "Z_f_0301.bin";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SdMatchedPackage {
    pub file_name: String,
    pub bytes: u64,
    pub sha256: String,
    pub expected_size_ok: bool,
    pub magic_ok: bool,
    pub lcg_tail_ok: bool,
    pub is_stock_c301: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SdRootReport {
    pub root_path: String,
    pub read_only: bool,
    pub matched_zf_packages: Vec<SdMatchedPackage>,
    pub other_bin_files: Vec<String>,
    pub appledouble_sidecars: Vec<String>,
    pub warnings: Vec<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DriveKind {
    SdCard,
    ExternalSsd,
    UsbDrive,
    Other,
}

impl DriveKind {
    pub fn is_sd_card(self) -> bool {
        matches!(self, DriveKind::SdCard)
    }

    pub fn is_ssd(self) -> bool {
        matches!(self, DriveKind::ExternalSsd)
    }

    pub fn badge(self) -> &'static str {
        match self {
            DriveKind::SdCard => "SD CARD",
            DriveKind::ExternalSsd => "SSD",
            DriveKind::UsbDrive => "USB DRIVE",
            DriveKind::Other => "OTHER DRIVE",
        }
    }
}

pub fn format_capacity_human(bytes: u64) -> String {
    if bytes == 0 {
        return "Unknown Size".to_string();
    }
    const TB: f64 = 1_000_000_000_000.0;
    const GB: f64 = 1_000_000_000.0;
    const MB: f64 = 1_000_000.0;
    let b = bytes as f64;
    if b >= TB {
        format!("{:.1} TB", b / TB)
    } else if b >= GB {
        format!("{:.1} GB", b / GB)
    } else {
        format!("{:.0} MB", b / MB)
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DetectedVolume {
    pub name: String,
    pub drive_name: String,
    pub capacity_bytes: u64,
    pub capacity_display: String,
    pub drive_type: DriveKind,
    pub protocol: String,
    pub path: PathBuf,
    pub is_nikon_hint: bool,
    /// Valid for this discovery only. Never persist an approval or volume identity.
    #[serde(skip)]
    pub mount_id: Option<u64>,
}

pub const SIDECAR_NOTICE: &str =
    "Remove AppleDouble sidecars (._*) from the card root before inserting it into the camera.";

#[cfg(any(test, windows, target_os = "macos"))]
fn camera_hint(name: &str, path: &Path) -> bool {
    let upper = name.to_ascii_uppercase();
    ["NIKON", "ZF", "Z F", "Z_F"]
        .iter()
        .any(|tag| upper.contains(tag))
        || path.join("DCIM").is_dir()
        || path.join(TARGET_SD_FILENAME).is_file()
        || path.join("Z_F_0301.BIN").is_file()
}

#[cfg(unix)]
fn mount_id(path: &Path) -> Option<u64> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::FileTypeExt;
    let m = fs::metadata(path).ok()?;
    // A card without a readable format has no folder, only its device.
    if m.is_dir() {
        Some(m.dev())
    } else {
        m.file_type().is_block_device().then(|| m.rdev())
    }
}

impl DetectedVolume {
    /// A reader can keep the same drive letter or mount path after a card swap.
    pub fn still_mounted(&self) -> bool {
        #[cfg(unix)]
        let current = mount_id(&self.path);
        #[cfg(windows)]
        let current = windows::mount_id(&self.path);
        #[cfg(not(any(unix, windows)))]
        let current = None;
        current.is_some() && current == self.mount_id
    }

    /// A card without a readable format has only a device path, no folder.
    pub fn readable(&self) -> bool {
        !self.path.starts_with("/dev") && !self.path.to_string_lossy().starts_with(r"\\.\")
    }

    /// Full hardware description required in drive selectors:
    /// `<Volume Name> · <Hardware Drive Name> · <Capacity> · [<DRIVE TYPE>]`
    pub fn selector_label(&self, badge: &str) -> String {
        let cap = if self.capacity_display.is_empty() {
            format_capacity_human(self.capacity_bytes)
        } else {
            self.capacity_display.clone()
        };
        let hw = if self.drive_name.trim().is_empty() {
            self.protocol.as_str()
        } else {
            self.drive_name.trim()
        };
        if hw.is_empty() {
            format!("{} · {} · [{}]", self.name, cap, badge)
        } else {
            format!(
                "{} · {} · {} · [{}]",
                self.name,
                hw,
                cap,
                badge
            )
        }
    }
}

#[derive(Debug, Clone)]
pub struct StageSdRequest {
    pub package_path: PathBuf,
    pub sd_root: PathBuf,
    pub backup_dir: Option<PathBuf>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BackedUpFile {
    pub original_name: String,
    pub backup_path: String,
    pub bytes: u64,
    pub original_sha256: String,
    pub backup_sha256: String,
    pub sha256_verified: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StageSdReceipt {
    pub schema: String,
    pub target: String,
    pub model: String,
    pub status: String,
    pub flashable: bool,
    pub outer_authentication_applied: bool,
    pub source_package_name: String,
    pub source_bytes: u64,
    pub source_sha256: String,
    pub source_header_rev32_ok: bool,
    pub source_lcg_tail_ok: bool,
    pub sd_root: String,
    pub deployed_path: String,
    pub deployed_filename: String,
    pub deployed_bytes: u64,
    pub deployed_readback_sha256: String,
    pub readback_sha256_verified: bool,
    pub single_zf_bin_at_root_verified: bool,
    pub backed_up_files: Vec<BackedUpFile>,
    pub removed_conflicting_bins: Vec<String>,
    pub removed_appledouble_sidecars: Vec<String>,
    pub remaining_appledouble_sidecars: Vec<String>,
    pub safety_notices: Vec<String>,
}

#[derive(Debug, Clone)]
pub struct StageSdResult {
    pub deployed_path: PathBuf,
    pub receipt_path: PathBuf,
    pub receipt: StageSdReceipt,
}

/// Case-insensitive wildcard match for Nikon Zf updater pattern `Z_F_????.BIN` (`0x40FEC3C8`).
pub fn matches_zf_update_pattern(name: &str) -> bool {
    let b = name.as_bytes();
    if b.len() != 12 {
        return false;
    }
    let upper: Vec<u8> = b.iter().map(|c| c.to_ascii_uppercase()).collect();
    &upper[0..4] == b"Z_F_" && &upper[8..12] == b".BIN"
}

/// Returns true if `name` is a macOS AppleDouble sidecar (`._*`) for a Zf firmware `.bin`
/// file (e.g., `._Z_f_0301.bin`, `._Z_F_0301.BIN`, or any `._Z_f_*.bin`).
pub fn is_zf_appledouble_sidecar(name: &str) -> bool {
    let Some(rest) = name.strip_prefix("._") else {
        return false;
    };
    let upper = rest.to_ascii_uppercase();
    upper.starts_with("Z_F_") && upper.ends_with(".BIN")
}

/// The output of `command`, or nothing when it takes longer than `limit`. It is killed then.
/// Only for commands that read: one that is cut off must not leave anything half done.
#[cfg(unix)]
pub fn output_within(
    command: &mut std::process::Command,
    limit: std::time::Duration,
) -> std::io::Result<Option<std::process::Output>> {
    use std::process::Stdio;
    let mut child = command.stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn()?;
    let pipe = child.stdout.take();
    let (tx, rx) = std::sync::mpsc::channel();
    // Read while it runs. A full pipe would stop the child.
    std::thread::spawn(move || {
        let mut text = Vec::new();
        let read = pipe.map_or(Ok(0), |mut pipe| pipe.read_to_end(&mut text));
        let _ = tx.send(read.map(|_| text));
    });
    match rx.recv_timeout(limit) {
        Ok(text) => {
            let status = child.wait()?;
            Ok(Some(std::process::Output { status, stdout: text?, stderr: Vec::new() }))
        }
        Err(_) => {
            let _ = child.kill();
            let _ = child.wait();
            Ok(None)
        }
    }
}

/// Whether `dir` is on a memory card, asked directly. For when the drive list could not be read.
pub fn on_card(dir: &Path) -> bool {
    #[cfg(target_os = "macos")]
    {
        macos::on_card(dir)
    }
    #[cfg(not(target_os = "macos"))]
    {
        let _ = dir;
        false
    }
}

mod boot_card;
pub use boot_card::{inspect_boot_card, BootCard, CardProblem};
#[cfg(target_os = "macos")]
pub use macos::format_sd_card;

/// The two layouts the app can give a card.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CardFormat {
    /// MBR with one FAT32 partition: the camera can start SAPP from it.
    Sapp,
    /// GPT with exFAT, as many computers set up a card.
    Gpt,
}
#[cfg(target_os = "macos")]
mod macos;
#[cfg(target_os = "linux")]
mod linux;
#[cfg(windows)]
mod windows;
#[cfg(windows)]
pub use windows::may_format;

/// Smaller media are floppy disks.
#[cfg(any(windows, target_os = "macos"))]
const SMALLEST_DRIVE: u64 = 4_000_000;

/// List every drive except the system disk, optical discs, floppy disks,
/// network shares and disk images. The list never selects a drive by itself:
/// a card in a USB reader can look exactly like a hard drive. Nothing means that
/// a drive did not answer in time.
pub fn detect_removable_volumes() -> Option<Vec<DetectedVolume>> {
    #[cfg(target_os = "macos")]
    let mut found = macos::volumes()?;
    #[cfg(target_os = "linux")]
    let mut found = linux::volumes();
    #[cfg(windows)]
    let mut found = windows::volumes();
    #[cfg(not(any(target_os = "macos", target_os = "linux", windows)))]
    let mut found: Vec<DetectedVolume> = Vec::new();

    // Sort real SD cards first, then Nikon-hinted volumes, then non-SSDs before SSDs, then alphabetically.
    found.sort_by(|a, b| {
        b.drive_type
            .is_sd_card()
            .cmp(&a.drive_type.is_sd_card())
            .then_with(|| b.is_nikon_hint.cmp(&a.is_nikon_hint))
            .then_with(|| a.drive_type.is_ssd().cmp(&b.drive_type.is_ssd()))
            .then_with(|| a.name.cmp(&b.name))
    });
    Some(found)
}

/// Suggest a fresh local backup directory path for SD card backups (never inside `sd_root`).
pub fn suggest_sd_backup_dir(base_parent: Option<&Path>, sd_root: &Path) -> PathBuf {
    let parent = base_parent
        .filter(|p| !p.as_os_str().is_empty())
        .map(Path::to_path_buf)
        .or_else(|| std::env::current_dir().ok())
        .unwrap_or_else(|| PathBuf::from("."));
    let raw_name = sd_root
        .file_name()
        .unwrap_or_default()
        .to_string_lossy()
        .into_owned();
    let sanitized: String = raw_name
        .chars()
        .map(|c| {
            if c.is_ascii_alphanumeric() || matches!(c, '-' | '_') {
                c
            } else {
                '_'
            }
        })
        .collect();
    let tag = if sanitized.is_empty() {
        "sd".to_string()
    } else {
        sanitized
    };
    let ts = utc_timestamp_compact();
    let base = format!("zf-sd-backup-{tag}-{ts}");
    let mut candidate = parent.join(&base);
    let mut idx = 1u32;
    while candidate.exists() {
        candidate = parent.join(format!("{base}-{idx}"));
        idx += 1;
    }
    candidate
}

/// Strictly read-only inspection of an SD card / folder root for Nikon Zf update staging.
/// Never creates, modifies, or deletes any file on the target volume.
pub fn inspect_sd_root(dir: &Path) -> Result<SdRootReport, RepackError> {
    if !dir.is_dir() {
        return Err(RepackError::Io {
            path: dir.to_path_buf(),
            source: std::io::Error::new(
                std::io::ErrorKind::NotFound,
                "selected path is not an accessible directory",
            ),
        });
    }

    let mut matched_zf_packages = Vec::new();
    let mut other_bin_files = Vec::new();
    let mut appledouble_sidecars = Vec::new();

    let entries = fs::read_dir(dir).map_err(|source| RepackError::Io {
        path: dir.to_path_buf(),
        source,
    })?;

    let mut names_and_paths = Vec::new();
    for entry_res in entries {
        let entry = entry_res.map_err(|source| RepackError::Io {
            path: dir.to_path_buf(),
            source,
        })?;
        let file_name = entry.file_name().to_string_lossy().into_owned();
        names_and_paths.push((file_name, entry.path()));
    }
    names_and_paths.sort_by(|a, b| a.0.cmp(&b.0));

    for (file_name, path) in names_and_paths {
        if file_name.starts_with("._") {
            appledouble_sidecars.push(file_name);
            continue;
        }
        let Ok(meta) = fs::metadata(&path) else {
            continue;
        };
        if !meta.is_file() {
            continue;
        }

        if matches_zf_update_pattern(&file_name) {
            let (bytes, sha256) = sha256_file(&path)?;
            let mut magic_ok = false;
            let mut lcg_tail_ok = false;
            if bytes >= BODY_OFFSET as u64 {
                if let Ok(mut f) = File::open(&path) {
                    let mut header = [0u8; BODY_OFFSET];
                    if f.read_exact(&mut header).is_ok() {
                        magic_ok = header[..4] == PACKAGE_MAGIC;
                        let mut digest = [0u8; 20];
                        digest.copy_from_slice(&header[HEADER_DIGEST_START..HEADER_DIGEST_END]);
                        lcg_tail_ok =
                            lcg_tail(&digest) == header[HEADER_TAIL_START..HEADER_TAIL_END];
                    }
                }
            }
            matched_zf_packages.push(SdMatchedPackage {
                file_name,
                bytes,
                expected_size_ok: bytes as usize == PACKAGE_SIZE,
                magic_ok,
                lcg_tail_ok,
                is_stock_c301: bytes as usize == PACKAGE_SIZE && sha256 == STOCK_PACKAGE_SHA256,
                sha256,
            });
        } else if file_name.to_ascii_uppercase().ends_with(".BIN") {
            other_bin_files.push(file_name);
        }
    }

    let mut warnings = Vec::new();
    if matched_zf_packages.is_empty() {
        warnings.push(
            "No Z_F_????.BIN firmware package found in this root directory (camera looks for Z_F_????.BIN at card root)."
                .to_string(),
        );
    }
    if matched_zf_packages.len() > 1 {
        warnings.push(format!(
            "Multiple ({}) Z_F_????.BIN packages found at root! Under #461 (0x40FECD80), the updater tie-breaks multiple .BIN files on the same card using version >= comparison. Keep only ONE Z_f_0301.bin on the card.",
            matched_zf_packages.len()
        ));
    }
    if !appledouble_sidecars.is_empty() {
        warnings.push(format!(
            "Detected {} AppleDouble sidecar file(s) at root: {}. {SIDECAR_NOTICE}",
            appledouble_sidecars.len(),
            appledouble_sidecars.join(", "),
        ));
    }
    for pkg in &matched_zf_packages {
        if !pkg.expected_size_ok || !pkg.magic_ok || !pkg.lcg_tail_ok {
            warnings.push(format!(
                "{} failed header sanity check (size_ok={}, magic_ok={}, lcg_tail_ok={}).",
                pkg.file_name, pkg.expected_size_ok, pkg.magic_ok, pkg.lcg_tail_ok
            ));
        }
    }

    Ok(SdRootReport {
        root_path: dir.display().to_string(),
        read_only: true,
        matched_zf_packages,
        other_bin_files,
        appledouble_sidecars,
        warnings,
    })
}

fn is_unsafe_sd_root(path: &Path) -> bool {
    let canonical = fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf());
    #[cfg(windows)]
    if windows::protected(&canonical) {
        return true;
    }
    let s = canonical.to_string_lossy();
    let trimmed = s.trim_end_matches(['/', '\\']);
    if trimmed.is_empty() {
        return true; // "/"
    }
    let lower = trimmed.to_ascii_lowercase();
    matches!(
        lower.as_str(),
        "/system"
            | "/users"
            | "/volumes"
            | "/applications"
            | "/library"
            | "/private"
            | "/etc"
            | "/usr"
            | "/bin"
            | "/sbin"
            | "/var"
            | "/home"
            | "/root"
            | "c:"
            | "c:\\windows"
    )
}

fn is_path_inside_dir(candidate: &Path, dir: &Path) -> bool {
    let Ok(dir_canon) = fs::canonicalize(dir) else {
        return false;
    };
    let mut cur = Some(candidate);
    while let Some(p) = cur {
        if let Ok(p_canon) = fs::canonicalize(p) {
            return p_canon.starts_with(&dir_canon);
        }
        cur = p.parent();
    }
    false
}

/// Stream-copy raw bytes from `src` to a brand-new `dst` (without xattrs/resource forks)
/// and fsync the destination file.
fn stream_copy_clean_create_new(
    src: &Path,
    dst: &Path,
    mut progress: impl FnMut(u64),
) -> Result<u64, RepackError> {
    if dst.exists() {
        return Err(RepackError::RefusingOverwrite(dst.to_path_buf()));
    }
    let src_file = File::open(src).map_err(|source| RepackError::Io {
        path: src.to_path_buf(),
        source,
    })?;
    let dst_file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(dst)
        .map_err(|source| {
            if source.kind() == std::io::ErrorKind::AlreadyExists {
                RepackError::RefusingOverwrite(dst.to_path_buf())
            } else {
                RepackError::Io {
                    path: dst.to_path_buf(),
                    source,
                }
            }
        })?;

    let mut reader = BufReader::with_capacity(1024 * 1024, src_file);
    let mut writer = BufWriter::with_capacity(1024 * 1024, dst_file);
    let mut buf = vec![0u8; 1024 * 1024];
    let mut total = 0u64;
    loop {
        let n = reader.read(&mut buf).map_err(|source| RepackError::Io {
            path: src.to_path_buf(),
            source,
        })?;
        if n == 0 {
            break;
        }
        writer.write_all(&buf[..n]).map_err(|source| RepackError::Io {
            path: dst.to_path_buf(),
            source,
        })?;
        total += n as u64;
        progress(total);
    }
    writer.flush().map_err(|source| RepackError::Io {
        path: dst.to_path_buf(),
        source,
    })?;
    let inner = writer.into_inner().map_err(|e| RepackError::Io {
        path: dst.to_path_buf(),
        source: e.into_error(),
    })?;
    inner.sync_all().map_err(|source| RepackError::Io {
        path: dst.to_path_buf(),
        source,
    })?;
    Ok(total)
}

/// Safely deploy a verified Nikon Zf C 3.01 package to an SD card root:
/// 1. Verify source package size (`107,820,261` B), magic (`42 06 01 F5`), rev-32B, and LCG tail.
/// 2. If any existing `Z_F_????.BIN` is on the card, require `backup_dir`, copy it there,
///    and verify exact backup SHA-256 before modifying the card.
/// 3. Remove all existing conflicting `Z_F_????.BIN` files at card root (enforcing single-BIN rule).
/// 4. Stream-copy the new package cleanly to `<sd-root>/Z_f_0301.bin` (no macOS xattrs/resource forks),
///    remove any `._Z_f_*.bin` / `._Z_F_*.BIN` AppleDouble sidecars, fsync, and read back to verify
///    exact SHA-256 equality with the source.
/// 5. Write `sd-staging-receipt.json` into `backup_dir` (or source package parent; never onto the SD card).
pub fn stage_package_to_sd(req: &StageSdRequest) -> Result<StageSdResult, RepackError> {
    stage_package_to_sd_with_progress(req, |_, _| {})
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum SdStage {
    Read,
    Prepare,
    Write,
    Verify,
    Finalize,
}

/// Reports cumulative package bytes per pass. Prepare and Finalize have no byte total.
pub fn stage_package_to_sd_with_progress(
    req: &StageSdRequest,
    mut progress: impl FnMut(SdStage, u64),
) -> Result<StageSdResult, RepackError> {
    // 1. Verify source package BEFORE touching the SD card
    if !req.package_path.is_file() {
        return Err(RepackError::NotAFile(req.package_path.clone()));
    }
    let src_meta = fs::metadata(&req.package_path).map_err(|source| RepackError::Io {
        path: req.package_path.clone(),
        source,
    })?;
    if src_meta.len() as usize != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "source Z_f_0301.bin package",
            expected: PACKAGE_SIZE,
            actual: src_meta.len() as usize,
        });
    }
    let mut header = [0u8; BODY_OFFSET];
    {
        let mut f = File::open(&req.package_path).map_err(|source| RepackError::Io {
            path: req.package_path.clone(),
            source,
        })?;
        f.read_exact(&mut header).map_err(|source| RepackError::Io {
            path: req.package_path.clone(),
            source,
        })?;
    }
    if header[..4] != PACKAGE_MAGIC {
        return Err(RepackError::InvalidMagic(hex::encode(&header[..4])));
    }
    let rev32_ok = check_header_reversed_32b(&header);
    if !rev32_ok {
        return Err(RepackError::HeaderReversedFieldMismatch);
    }
    let mut digest = [0u8; 20];
    digest.copy_from_slice(&header[HEADER_DIGEST_START..HEADER_DIGEST_END]);
    let lcg_tail_ok = lcg_tail(&digest) == header[HEADER_TAIL_START..HEADER_TAIL_END];
    if !lcg_tail_ok {
        return Err(RepackError::SdStagingFailed(
            "source package failed 12-byte header LCG tail verification (0x254..0x260)".to_string(),
        ));
    }
    progress(SdStage::Read, 0);
    let (source_bytes, source_sha256) =
        sha256_file_with_progress(&req.package_path, |n| progress(SdStage::Read, n))?;
    if source_bytes as usize != PACKAGE_SIZE {
        return Err(RepackError::InvalidSize {
            label: "source Z_f_0301.bin package",
            expected: PACKAGE_SIZE,
            actual: source_bytes as usize,
        });
    }

    progress(SdStage::Prepare, 0);
    // 2. Validate SD root directory
    if !req.sd_root.is_dir() {
        return Err(RepackError::Io {
            path: req.sd_root.clone(),
            source: std::io::Error::new(
                std::io::ErrorKind::NotFound,
                "SD card root is not an accessible directory",
            ),
        });
    }
    if is_unsafe_sd_root(&req.sd_root) {
        return Err(RepackError::UnsafeSdRoot(req.sd_root.clone()));
    }

    let before_report = inspect_sd_root(&req.sd_root)?;

    // 3. Mandatory backup if any existing Z_F_????.BIN exists on the card
    let mut backed_up_files = Vec::new();
    if !before_report.matched_zf_packages.is_empty() {
        let backup_dir = req
            .backup_dir
            .as_ref()
            .filter(|d| !d.as_os_str().is_empty())
            .ok_or(RepackError::SdBackupRequired)?;
        if is_path_inside_dir(backup_dir, &req.sd_root) {
            return Err(RepackError::SdStagingFailed(
                "backup directory must be outside the SD card root".to_string(),
            ));
        }
        fs::create_dir_all(backup_dir).map_err(|source| RepackError::Io {
            path: backup_dir.clone(),
            source,
        })?;
        for existing in &before_report.matched_zf_packages {
            let orig_path = req.sd_root.join(&existing.file_name);
            let dst_backup = backup_dir.join(&existing.file_name);
            stream_copy_clean_create_new(&orig_path, &dst_backup, |_| {})?;
            let (bk_bytes, bk_sha256) = sha256_file(&dst_backup)?;
            if bk_bytes != existing.bytes || bk_sha256 != existing.sha256 {
                return Err(RepackError::SdStagingFailed(format!(
                    "backup SHA-256 verification failed for {} (expected {}, got {})",
                    existing.file_name, existing.sha256, bk_sha256
                )));
            }
            backed_up_files.push(BackedUpFile {
                original_name: existing.file_name.clone(),
                backup_path: dst_backup.display().to_string(),
                bytes: bk_bytes,
                original_sha256: existing.sha256.clone(),
                backup_sha256: bk_sha256,
                sha256_verified: true,
            });
        }
    }

    // 4. Remove all existing conflicting Z_F_????.BIN files at SD root
    let mut removed_conflicting_bins = Vec::new();
    for existing in &before_report.matched_zf_packages {
        let p = req.sd_root.join(&existing.file_name);
        fs::remove_file(&p).map_err(|source| RepackError::Io {
            path: p,
            source,
        })?;
        removed_conflicting_bins.push(existing.file_name.clone());
    }

    // 5. Copy new package cleanly to <sd-root>/Z_f_0301.bin and fsync
    let deployed_path = req.sd_root.join(TARGET_SD_FILENAME);
    progress(SdStage::Write, 0);
    let written_bytes = stream_copy_clean_create_new(&req.package_path, &deployed_path, |n| {
        progress(SdStage::Write, n)
    })?;
    if written_bytes as usize != PACKAGE_SIZE {
        return Err(RepackError::SdStagingFailed(format!(
            "wrote {written_bytes} bytes to {}, expected {PACKAGE_SIZE}",
            deployed_path.display()
        )));
    }

    // 6. Remove any ._Z_f_*.bin / ._Z_F_*.BIN AppleDouble sidecars at root
    let mut removed_appledouble_sidecars = Vec::new();
    if let Ok(entries) = fs::read_dir(&req.sd_root) {
        let mut to_remove = Vec::new();
        for entry in entries.flatten() {
            let name = entry.file_name().to_string_lossy().into_owned();
            if is_zf_appledouble_sidecar(&name) {
                to_remove.push((name, entry.path()));
            }
        }
        to_remove.sort_by(|a, b| a.0.cmp(&b.0));
        for (name, p) in to_remove {
            fs::remove_file(&p).map_err(|source| RepackError::Io {
                path: p,
                source,
            })?;
            removed_appledouble_sidecars.push(name);
        }
    }

    // 7. Read back <sd-root>/Z_f_0301.bin and verify exact SHA-256 equality with source
    progress(SdStage::Verify, 0);
    let (deployed_bytes, deployed_readback_sha256) =
        sha256_file_with_progress(&deployed_path, |n| progress(SdStage::Verify, n))?;
    if deployed_bytes != source_bytes || deployed_readback_sha256 != source_sha256 {
        return Err(RepackError::SdStagingFailed(format!(
            "SD readback SHA-256 mismatch for {}: expected {source_sha256} ({source_bytes} B), got {deployed_readback_sha256} ({deployed_bytes} B)",
            deployed_path.display()
        )));
    }

    progress(SdStage::Finalize, 0);
    // 8. Re-inspect SD root to confirm single Z_F_????.BIN at root
    let after_report = inspect_sd_root(&req.sd_root)?;
    let single_zf_bin_at_root_verified = after_report.matched_zf_packages.len() == 1
        && after_report.matched_zf_packages[0]
            .file_name
            .eq_ignore_ascii_case(TARGET_SD_FILENAME)
        && after_report.matched_zf_packages[0].sha256 == source_sha256;
    if !single_zf_bin_at_root_verified {
        return Err(RepackError::SdStagingFailed(
            "post-staging SD root check did not confirm a single matching Z_f_0301.bin at root"
                .to_string(),
        ));
    }

    // 9. Write staging receipt JSON in backup_dir (if given) or source package's parent folder
    let receipt_dir = if let Some(bk) = req.backup_dir.as_ref().filter(|d| !d.as_os_str().is_empty()) {
        if is_path_inside_dir(bk, &req.sd_root) {
            return Err(RepackError::SdStagingFailed(
                "backup/receipt directory must be outside the SD card root".to_string(),
            ));
        }
        fs::create_dir_all(bk).map_err(|source| RepackError::Io {
            path: bk.clone(),
            source,
        })?;
        bk.clone()
    } else {
        req.package_path
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .map(Path::to_path_buf)
            .unwrap_or_else(|| PathBuf::from("."))
    };

    let receipt = StageSdReceipt {
        schema: SD_STAGING_RECEIPT_SCHEMA.to_string(),
        target: TARGET_ID.to_string(),
        model: MODEL_NAME.to_string(),
        status: AUTH_STATUS.to_string(),
        flashable: false,
        outer_authentication_applied: false,
        source_package_name: req
            .package_path
            .file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .into_owned(),
        source_bytes,
        source_sha256,
        source_header_rev32_ok: rev32_ok,
        source_lcg_tail_ok: lcg_tail_ok,
        sd_root: req.sd_root.display().to_string(),
        deployed_path: deployed_path.display().to_string(),
        deployed_filename: TARGET_SD_FILENAME.to_string(),
        deployed_bytes,
        deployed_readback_sha256,
        readback_sha256_verified: true,
        single_zf_bin_at_root_verified,
        backed_up_files,
        removed_conflicting_bins,
        removed_appledouble_sidecars,
        remaining_appledouble_sidecars: after_report.appledouble_sidecars,
        safety_notices: vec![
            "PACKAGED_INTERNAL_INTEGRITY_ONLY: Outer vendor RSA signature is NOT applied. Local packaging/SD readback verification does NOT prove camera update admission or flash safety.".to_string(),
            "Safely eject the SD card from your computer BEFORE removing it.".to_string(),
            "Disconnect any USB cable from the Nikon Zf BEFORE opening Setup -> Firmware version (USB disables the update menu on EXPEED 7 bodies).".to_string(),
            "Maintain a verified sappOS-zf 128 MiB NOR backup (nor pull) before touching camera flash.".to_string(),
        ],
    };

    let mut receipt_path = receipt_dir.join("sd-staging-receipt.json");
    if receipt_path.exists() {
        let ts = utc_timestamp_compact();
        receipt_path = receipt_dir.join(format!("sd-staging-receipt-{ts}.json"));
        let mut idx = 1u32;
        while receipt_path.exists() {
            receipt_path = receipt_dir.join(format!("sd-staging-receipt-{ts}-{idx}.json"));
            idx += 1;
        }
    }
    let mut json = serde_json::to_string_pretty(&receipt).map_err(|e| {
        RepackError::SdStagingFailed(format!("failed to serialize staging receipt JSON: {e}"))
    })?;
    json.push('\n');
    {
        let mut f = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&receipt_path)
            .map_err(|source| RepackError::Io {
                path: receipt_path.clone(),
                source,
            })?;
        f.write_all(json.as_bytes()).map_err(|source| RepackError::Io {
            path: receipt_path.clone(),
            source,
        })?;
        f.sync_all().map_err(|source| RepackError::Io {
            path: receipt_path.clone(),
            source,
        })?;
    }

    Ok(StageSdResult {
        deployed_path,
        receipt_path,
        receipt,
    })
}

#[cfg(test)]
mod volume_tests {
    use super::*;

    #[test]
    fn camera_hint_never_grants_drive_approval_and_identity_is_transient() {
        #[cfg(windows)]
        let path = PathBuf::from(format!("{}\\", std::env::var("SystemDrive").unwrap()));
        #[cfg(not(windows))]
        let path = std::env::temp_dir();
        #[cfg(windows)]
        let id = windows::mount_id(&path).unwrap();
        #[cfg(not(windows))]
        let id = mount_id(&path).unwrap();
        let mut volume = DetectedVolume {
            name: "NIKON".into(),
            drive_name: "Generic Reader".into(),
            capacity_bytes: 0,
            capacity_display: String::new(),
            drive_type: DriveKind::UsbDrive,
            protocol: "USB".into(),
            is_nikon_hint: camera_hint("NIKON", &path),
            path,
            mount_id: Some(id),
        };
        assert!(volume.is_nikon_hint && volume.still_mounted());
        let json = serde_json::to_value(&volume).unwrap();
        assert!(json.get("mount_id").is_none());
        volume.mount_id = Some(id ^ 1);
        assert!(!volume.still_mounted());
        volume.mount_id = None;
        assert!(!volume.still_mounted());
    }
}
