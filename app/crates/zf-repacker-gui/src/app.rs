use crate::theme::locale::{fill, t};

use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::sync::mpsc::{self, Receiver, Sender};
use std::thread;

use eframe::egui::{self, Frame, Margin, RichText, Stroke};
use zf_repacker_core::classify::{
    auto_discover_nearby_inputs, classify_path, discover_sibling_key_file,
    suggest_fresh_output_dir, DetectedFileKind, NearbyDiscovery, PathClassification,
    SiblingKeyHint, SiblingKeySlot,
};
use zf_repacker_core::constants::{PACKAGE_SIZE, STOCK_EG_PAYLOAD_SHA256, STOCK_EG_SHA256};
use zf_repacker_core::crypto::{
    is_valid_hex_len, validate_key_material, InlineKeyHex, KeyMaterialInput, KeyMaterialMode,
    KeyValidationReport,
};
use zf_repacker_core::eg::{
    format_c301_patch_version, validate_updatable_c301_version, VersionMode,
};
use zf_repacker_core::modlib::{
    build_banks, embedded_library_info, resolve_bank_selection, AfModelSelection, BankBuildRequest,
    EmbeddedLibraryInfo, ModBuildMode, ResolvedBankSelection, AF_BANK_ID, W2_LIMIT, W2_STOCK_END,
};
use zf_repacker_core::repack::{repack_package, ProgressEvent, RepackRequest};
use zf_repacker_core::wifi_region::{default_wifi_region, validate_wifi_region};
use zf_repacker_core::sd::{
    detect_removable_volumes, inspect_boot_card,
    stage_package_to_sd_with_progress, BootCard, CardFormat, DetectedVolume, SdStage, StageSdRequest,
};

use crate::motion;
use crate::prefs::{expand_tilde_path, load_prefs, portable_path, save_prefs, UserPrefs};
use crate::sapp_guard::{
    scan_backups, stock_image, BackupInfo, CheckedWrite, EgSource, FlashPlan,
    session_stamp, Modded, Review, SnorSource, DAMAGED, ERASED_CRC, HALF_SETTINGS, UNCLEAR_SETTINGS, MODEL_LOST,
    NOT_REBUILT,
};
use crate::sapp_runner::{
    detect_usb_sapp_ports, locate_sapp_bundle, SappBackgroundJob, SappBundlePaths, SappJobKind,
};
use crate::theme::{self, StatusTone};
use crate::views;
use crate::widgets;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ActiveTab {
    ModStudio,
    AfModels,
    SappFlash,
    BuildEg,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ProbeSlot {
    Stock,
    Eg,
    Stream,
    K8,
    KeyJson,
}

/// A probe can finish after the picker has been cleared or replaced.
#[derive(Default)]
pub struct FileInput {
    pub path: String,
    pub class: Option<PathClassification>,
    pub probing: bool,
    generation: u64,
}

impl FileInput {
    fn invalidate(&mut self) {
        self.generation = self.generation.wrapping_add(1);
        self.class = None;
        self.probing = false;
    }

    fn accept(&mut self, classification: PathClassification) {
        self.invalidate();
        self.path = classification.path.display().to_string();
        self.class = Some(classification);
    }
}

fn classify_input(path: &Path) -> (PathClassification, Option<SiblingKeyHint>) {
    let classification = classify_path(path);
    let sibling = match classification.kind {
        DetectedFileKind::XorBodyStream | DetectedFileKind::DigestSuffixK8 => {
            discover_sibling_key_file(path)
        }
        _ => None,
    };
    (classification, sibling)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum KeyEntryMode {
    KeyJsonFile,
    StreamAndK8Files,
    ManualHex,
}

#[derive(Clone, Debug, Default)]
pub enum KeyValidationUiState {
    #[default]
    Idle,
    Running,
    Done(Result<KeyValidationReport, String>),
}

pub enum ProbeWorkerMsg {
    SlotClassified {
        slot: ProbeSlot,
        gen_id: u64,
        classification: PathClassification,
        sibling: Option<SiblingKeyHint>,
    },
    DroppedClassified {
        tab: ActiveTab,
        items: Vec<(PathClassification, Option<SiblingKeyHint>)>,
    },
    NearbyDiscovered(NearbyDiscovery),
    KeyValidated {
        gen_id: u64,
        result: Result<KeyValidationReport, String>,
    },
}

pub struct BuildReceipt {
    pub version: String,
    pub path: PathBuf,
    pub hash: String,
    pub stage: Option<Result<PathBuf, String>>,
}

enum BuildMessage {
    Progress(ProgressEvent),
    Staging(SdStage, u64),
    Finished(Result<BuildReceipt, String>),
}

// Separate results survive a source switch. Both sources use the same lifecycle.
#[derive(Default)]
pub struct BuildState {
    rx: Option<Receiver<BuildMessage>>,
    started: Option<std::time::Instant>,
    staging: Option<SdStage>,
    pub progress: f32,
    pub label: String,
    pub result: Option<Result<BuildReceipt, String>>,
}

impl BuildState {
    pub fn meter_id(&self) -> impl std::hash::Hash {
        (self.started, self.staging)
    }

    pub fn is_copying(&self) -> bool {
        self.staging.is_some()
    }

    pub fn measured(&self) -> bool {
        !matches!(self.staging, Some(SdStage::Prepare | SdStage::Finalize))
    }

    pub fn percent(&self) -> String {
        if self.measured() {
            format!("{}%", (100. * self.progress).floor() as u32)
        } else {
            "…".into()
        }
    }

    pub fn running(&self) -> bool {
        self.rx.is_some()
    }
    fn poll(&mut self) {
        let Some(rx) = &self.rx else {
            return;
        };
        loop {
            match rx.try_recv() {
                Ok(BuildMessage::Progress(ev)) => {
                    // Core announces each step before it runs.
                    if ev.step == 0 || ev.step > ev.total_steps {
                        continue;
                    }
                    self.progress = (ev.step - 1) as f32 / ev.total_steps as f32;
                    self.label = fill(
                        "STEP {}/{}: {}",
                        &[&ev.step, &ev.total_steps, &t(&ev.title)],
                    );
                }
                Ok(BuildMessage::Staging(stage, bytes)) => {
                    self.staging = Some(stage);
                    self.progress = (bytes as f64 / PACKAGE_SIZE as f64).min(1.) as f32;
                    self.label = t(match stage {
                        SdStage::Read => "1/3 · Reading package",
                        SdStage::Prepare => "Checking SD card and backing up existing files",
                        SdStage::Write => "2/3 · Writing to SD card",
                        SdStage::Verify => "3/3 · Verifying SD readback",
                        SdStage::Finalize => "Checking SD contents and saving receipt",
                    })
                    .into();
                    if self.measured() {
                        self.label.push_str(&format!(
                            " · {:.1}/{:.1} MiB",
                            bytes as f64 / 1048576.,
                            PACKAGE_SIZE as f64 / 1048576.
                        ));
                    }
                }
                Ok(BuildMessage::Finished(result)) => {
                    if result
                        .as_ref()
                        .is_ok_and(|r| !matches!(r.stage, Some(Err(_))))
                    {
                        self.progress = 1.;
                    }
                    self.result = Some(result);
                    self.rx = None;
                    return;
                }
                Err(mpsc::TryRecvError::Empty) => return,
                Err(mpsc::TryRecvError::Disconnected) => {
                    self.result = Some(Err(t("Build worker stopped unexpectedly.").into()));
                    self.rx = None;
                    return;
                }
            }
        }
    }
}

/// Wakes the window when a scan thread ends, also when it panicked.
struct Wake(egui::Context, bool);

impl Drop for Wake {
    fn drop(&mut self) {
        if self.1 {
            self.0.request_repaint();
        }
    }
}

/// A question to the system that can take seconds. It runs beside the window, one at a time.
pub struct Scan<T> {
    pub find: fn() -> T,
    rx: Option<Receiver<T>>,
    /// Asked for while it ran, so the running one can be too old.
    again: bool,
}

impl<T: Send + 'static> Scan<T> {
    fn new(find: fn() -> T) -> Self {
        Self { find, rx: None, again: false }
    }

    pub fn running(&self) -> bool {
        self.rx.is_some()
    }

    /// `news` says whether the answer changes the picture. Only then the window wakes.
    fn start(&mut self, ctx: &egui::Context, news: impl FnOnce(&T) -> bool + Send + 'static) {
        if self.running() {
            return;
        }
        let (tx, rx) = mpsc::channel();
        let (find, repaint) = (self.find, ctx.clone());
        self.rx = Some(rx);
        thread::spawn(move || {
            let mut wake = Wake(repaint, true);
            // Declared after the guard, so the channel is closed before the window wakes.
            let tx = tx;
            let found = find();
            wake.1 = news(&found);
            let _ = tx.send(found);
        });
    }

    /// Something once the scan has ended. It holds nothing if the scan gave no answer.
    fn poll(&mut self) -> Option<Option<T>> {
        let found = match self.rx.as_ref()?.try_recv() {
            Ok(found) => Some(found),
            Err(mpsc::TryRecvError::Empty) => return None,
            Err(mpsc::TryRecvError::Disconnected) => None,
        };
        self.rx = None;
        Some(found)
    }
}

/// Optional check of any file against a published SHA-256.
#[derive(Default)]
pub struct ShaCheck {
    pub path: PathBuf,
    pub result: Option<Result<String, String>>,
    pub expected: String,
}

/// The guided order of the USB page. A step opens when the one before is done.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum UsbStep {
    Card,
    Connect,
    Backup,
    Verify,
    Write,
}

impl UsbStep {
    pub fn label(self) -> &'static str {
        match self {
            Self::Card => "Card",
            Self::Connect => "Connect",
            Self::Backup => "Back up",
            Self::Verify => "Verify backup",
            Self::Write => "Build / Flash",
        }
    }
}

/// Where an entry of the top bar leads.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Go {
    Tab(ActiveTab),
    Usb(UsbStep),
}

/// One entry of the top bar, from left to right in the order of the work.
#[derive(Clone, Copy, Debug)]
pub struct TopStep {
    pub label: &'static str,
    pub go: Go,
    pub active: bool,
    pub done: bool,
    pub open: bool,
}

impl ShaCheck {
    pub fn of(path: &Path) -> Self {
        Self {
            result: Some(
                zf_repacker_core::crypto::sha256_file(path)
                    .map(|(_, hash)| hash)
                    .map_err(|e| e.to_string()),
            ),
            path: path.into(),
            expected: String::new(),
        }
    }
}

pub struct RepackerApp {
    pub tab: ActiveTab,
    pub last_install_tab: ActiveTab,

    // Embedded ZFMLIB02 library metadata
    pub lib_info: std::rc::Rc<EmbeddedLibraryInfo>,
    pub lib_load_error: Option<String>,

    // Shared background classifier channel
    pub probe_tx: Sender<ProbeWorkerMsg>,
    pub probe_rx: Receiver<ProbeWorkerMsg>,
    pub nearby_scanning: bool,

    // Inline feedback banner (ok, message)
    pub status_hint: Option<(bool, String)>,
    displayed_hint: Option<(bool, String)>,

    /// The user accepted the warning. Asked at every start, because nothing is
    /// saved before a folder is chosen.
    pub agreed: bool,
    /// The one folder for backups, builds, settings and temporary files is set.
    pub folder_chosen: bool,
    pub folder_error: Option<&'static str>,
    /// The user wants to close the app while it is busy. True after the first yes.
    pub close_ask: Option<bool>,
    pub close_sure: bool,
    /// Both confirmations were given.
    pub allow_close: bool,
    /// An earlier write was never confirmed, for example after a force quit.
    pub unfinished_write: bool,
    /// When the first write with settings started that nothing has confirmed since.
    pub settings_open: Option<String>,
    /// When the note of an older app was written. It did not say whether settings were written.
    pub older_note: Option<String>,
    /// The note of an unconfirmed write is there, also after its question was answered.
    pub write_open: bool,
    /// The bootloader changed during a write. Until someone confirms that it was repaired, the
    /// camera must stay switched on.
    pub boot_alarm: bool,
    pub boot_sure: bool,
    last_note_look: std::time::Instant,
    /// The note before the current write.
    earlier_write: Option<Note>,
    /// Confirmed notes that could not be deleted yet.
    stale_notes: Vec<PathBuf>,
    /// The last write can be checked again.
    pub recheck: Option<Recheck>,
    /// A check found a difference outside the firmware. Nothing here repairs that area, so this stays
    /// until the app closes.
    pub outside_differs: bool,
    /// The firmware file that the last job refused.
    refused_eg: Option<PathBuf>,
    /// The chosen recovery file, if a backup receipt proves that it was read from a camera.
    pub recovery_record: Option<PathBuf>,

    // Saved in the chosen folder
    prefs_dirty: bool,
    pub reduce_motion: bool,
    pub dark_mode: bool,

    // --- Shared Stock FW + Key Material (shared by both SD sources) ---
    pub stock: FileInput,

    pub key_mode: KeyMaterialMode,
    pub key_entry_mode: KeyEntryMode,
    pub stream: FileInput,

    pub k8: FileInput,

    pub key_json: FileInput,

    // In-memory-only manual hex key inputs (NEVER persisted to prefs.json, scrubbed on clear/drop)
    pub manual_aes_key: String,
    pub manual_ctr_iv: String,
    pub manual_k8_hex: String,
    pub manual_keys_visible: bool,
    pub key_validation: KeyValidationUiState,
    key_validation_gen: u64,

    // --- Tab 01: Mod Studio & Tab 02: AF Models ---
    pub selected_optional_banks: BTreeSet<String>,
    pub expanded_banks: BTreeSet<String>,
    pub af_selection: AfModelSelection,
    pub wifi_region_on: bool,
    pub wifi_region: String,
    pub mod_target_version: String,
    /// Set only after the user confirmed the drive in its own dialog.
    pub mod_stage_sd_target: String,
    /// The drive the user clicked, waiting for that confirmation.
    pub drive_ask: Option<DetectedVolume>,

    pub mod_build: BuildState,
    pub eg_build: BuildState,
    // --- Step 03: Build FW (Selected Mod Banks or Custom .eg.bin) ---
    pub build_fw_custom_eg: bool,
    pub eg: FileInput,
    pub fix_eg_crc: bool,

    pub custom_version: String,

    pub detected_volumes: Vec<DetectedVolume>,
    pub drive_scan: Scan<Option<Vec<DetectedVolume>>>,
    /// The last scan got no answer from a drive, so the list can be old.
    pub drives_unanswered: bool,
    pub port_scan: Scan<Option<Vec<String>>>,
    /// Wakes the window when a scan ends.
    repaint: egui::Context,
    // --- Workflow B: Keyless USB SAPP Direct NOR Flash ---
    pub sapp_bundle: Option<SappBundlePaths>,
    pub sapp_bundle_error: Option<String>,
    pub sapp_backup_dir: String,
    pub sapp_images: Vec<EgSource>,
    pub sapp_stock_eg_path: String,
    pub sapp_recovery: Option<EgSource>,
    /// Result of the last file choice: accepted or not, and the text to show.
    pub sapp_pick: Option<(bool, String)>,
    /// The file chosen for a recovery holds mods, so Nikon's original can be rebuilt from it.
    pub recovery_modded: bool,
    /// Its checksum is erased, so only that original can go back.
    pub recovery_erased: bool,
    /// A file that Nikon's original cannot be rebuilt from, and the reason.
    pub unusable_eg: Option<(PathBuf, &'static str)>,
    /// AF models in the chosen file that are not from zf-mods.
    /// AF models in the starting file that are not from zf-mods.
    unknown_models: Vec<String>,
    /// The user's choice: leave them, or overwrite them with the models of step 2.
    pub keep_unknown_models: bool,
    /// Check of the selected card, with the mount it belongs to.
    pub sapp_card: Option<(PathBuf, BootCard)>,
    pub card_format: Option<(CardFormat, Receiver<Result<(), String>>)>,
    /// The window that puts a card back to GPT.
    pub gpt_open: bool,
    pub usb_step: UsbStep,
    /// The user confirmed that the camera is fully working. Needed before a backup.
    pub camera_works: bool,
    /// The saved backup of this camera. Cleared by every write.
    pub sapp_backup: Option<BackupInfo>,
    /// A second read of the camera was identical to `sapp_backup`. Unlocks writing.
    pub sapp_verified: bool,
    pub sha_check: Option<ShaCheck>,
    /// The second of the two confirmations is on screen.
    pub sapp_final: bool,
    /// Recovery: the user says that the camera worked with the chosen firmware (checkbox, answer).
    pub image_works: (bool, bool),
    /// Second confirmation before an update file is copied to a card.
    pub fw_copy_review: bool,
    /// The SD card way makes no backup. Recommend one, once per start.
    pub sd_backup_ask: bool,
    sd_backup_asked: bool,
    pub sapp_recovery_mode: bool,
    /// Advanced recovery: settings and calibration (SNOR) together with the firmware.
    pub snor_mode: bool,
    pub sapp_snor: Option<SnorSource>,
    pub snor_pick: Option<(bool, String)>,
    /// A settings file of unclear date that waits for a yes, and whether it is ticked.
    pub snor_unclear: Option<(SnorSource, bool)>,
    /// The caution before the advanced recovery is on screen. Holds its checkbox.
    pub snor_caution: Option<bool>,
    pub sapp_tty_override: String,
    pub sapp_eg_version: String,
    pub sapp_preflight: Option<FlashPlan>,
    /// The plan of the write that runs now.
    pub sapp_writing: Option<FlashPlan>,
    pub sapp_review: Option<Review>,
    pub sapp_confirmed: bool,
    pub sapp_job: Option<SappBackgroundJob>,
    pub sapp_detected_ports: Vec<String>,
    pub sapp_last_port_scan: std::time::Instant,
    pub sapp_probed_tty: Option<String>,
    pub sapp_probed_version: Option<String>,
}

fn fallback_lib_info() -> EmbeddedLibraryInfo {
    EmbeddedLibraryInfo {
        tag: "—".into(),
        base_bank_id: "base-essentials".into(),
        index_sha256: String::new(),
        stock_package_sha256: String::new(),
        stock_eg_sha256: String::new(),
        official_versions: BTreeMap::new(),
        banks: Vec::new(),
        af_slots: Vec::new(),
        features: Vec::new(),
        antirequisite_modules: BTreeMap::new(),
        release_hashes_text: String::new(),
    }
}

const WRITE_NOTE: &str = "WRITE-NOT-CONFIRMED.txt";
/// The second line of the note. A note of an older app has neither.
const SETTINGS_NOTE: &str = "Settings and calibration (SNOR) were part of this write.\n";
const FIRMWARE_NOTE: &str = "Only the firmware (EG) was part of this write.\n";
/// An extra line. Older apps skip it.
/// The USB helper adds it too, see zf_sapp_usb.py.
const BOOT_NOTE: &str = "The bootloader has changed. Do not switch the camera off.\n";
/// The third line, in the form of the session folder names.
const SINCE_NOTE: &str = "First write with settings: ";
/// Kept when the note of an older app is written again.
const OLDER_NOTE: &str = "Note of an older app written: ";

/// A complete write of the firmware alone whose final check is missing or found a difference in the firmware only.
#[derive(Clone)]
pub struct Recheck {
    source: EgSource,
    /// What the camera should hold beside the firmware, in the helper's words.
    rest: String,
}

/// What the note of an unconfirmed write says. Both are times as `started` gives them.
#[derive(Clone, Debug, PartialEq, Eq)]
struct Note {
    settings: Option<String>,
    older: Option<String>,
    boot: bool,
}

impl Note {
    /// Both writes are open. The earlier one with settings counts.
    fn and(self, other: Note) -> Note {
        let older = earliest(self.older, other.older);
        let boot = self.boot || other.boot;
        match earliest(self.settings, other.settings) {
            // The older app may have written settings too.
            Some(since) => Note { settings: earliest(Some(since), older), older: None, boot },
            None => Note { settings: None, older, boot },
        }
    }
}

/// The local time in the form of the session folder names, then the seconds since 1970,
/// which no time zone moves. Notes of earlier builds have only the first.
fn started(time: std::time::SystemTime) -> String {
    format!("{} {}", crate::platform::local_stamp(time), seconds(time))
}

fn seconds(time: std::time::SystemTime) -> u64 {
    time.duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_secs())
}

/// None if the note does not hold a time of the form that `started` writes.
fn split_time(time: &str) -> Option<(&str, Option<u64>)> {
    let (stamp, secs) = match time.split_once(' ') {
        Some((stamp, secs)) => (stamp, Some(secs.parse().ok()?)),
        None => (time, None),
    };
    let digit = |(i, c): (usize, u8)| if i == 8 { c == b'-' } else { c.is_ascii_digit() };
    (stamp.len() == 15 && stamp.bytes().enumerate().all(digit)).then_some((stamp, secs))
}

fn earliest(a: Option<String>, b: Option<String>) -> Option<String> {
    let times: Vec<String> = a.into_iter().chain(b).collect();
    // An unknown time may be the earliest, so it stays unknown.
    if let Some(unknown) = times.iter().find(|t| split_time(t).is_none()) {
        return Some(unknown.clone());
    }
    let stamp = times.iter().filter_map(|t| split_time(t)).map(|t| t.0).min()?;
    let secs = times.iter().filter_map(|t| split_time(t)?.1).min();
    Some(secs.map_or_else(|| stamp.into(), |secs| format!("{stamp} {secs}")))
}

/// A start time that nobody knows. `split_time` does not read it.
const UNKNOWN_TIME: &str = "unknown";

/// When the file was written.
fn written(path: &Path) -> String {
    let time = std::fs::metadata(path).and_then(|m| m.modified());
    time.map_or_else(|_| UNKNOWN_TIME.into(), started)
}

/// Whether a backup is from before the write that nothing has confirmed.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BackupAge {
    Before,
    After,
    Unclear,
}

/// Deleted, or already gone from a folder that can be reached.
fn deleted(path: &Path) -> bool {
    match std::fs::remove_file(path) {
        Ok(()) => true,
        Err(e) => e.kind() == std::io::ErrorKind::NotFound && path.parent().is_some_and(Path::is_dir),
    }
}

/// Says what went wrong and how to finish with the tool of the system.
fn format_failed(format: CardFormat, reason: &str) -> String {
    let text = match format {
        CardFormat::Sapp => "The card was not formatted. {}. Read how to erase a card in Disk Utility, then format it there as ExFAT with Master Boot Record.",
        CardFormat::Gpt => "The card was not formatted. {}. Read how to erase a card in Disk Utility, then format it there as ExFAT with GUID Partition Map.",
    };
    fill(text, &[&t(reason).trim_end_matches(['.', '。'])])
}

impl RepackerApp {
    /// Start with the warning and the choice of a folder. Nothing is read from or
    /// written to a user profile or a system folder.
    pub fn new(cc: &eframe::CreationContext<'_>) -> Self {
        crate::platform::guard_quit(cc);
        let mut app = Self::from_prefs(cc, UserPrefs::default(), Vec::new(), Vec::new());
        app.refresh_sd_volumes();
        app.refresh_sapp_usb_ports();
        app.agreed = false;
        app.folder_chosen = false;
        app
    }

    /// The one folder that holds all backups, in Finder or Explorer.
    pub fn reveal_backups(&self) {
        crate::platform::reveal(&expand_tilde_path(&self.sapp_backup_dir));
    }

    /// Use this folder for everything the app writes, and load the settings in it.
    pub fn open_folder(&mut self, ctx: &egui::Context, folder: &Path) {
        self.folder_error = crate::platform::folder_problem(folder, &self.detected_volumes, self.drives_unanswered);
        if self.folder_error.is_some() {
            return;
        }
        crate::platform::set_folder(folder);
        let saved = load_prefs(folder);
        let fresh = saved.is_none();
        let mut prefs = saved.unwrap_or_else(|| UserPrefs {
            language: theme::locale::tag().into(),
            dark_mode: self.dark_mode,
            reduce_motion: self.reduce_motion,
            ..Default::default()
        });
        prefs.sapp_backup_dir = folder.display().to_string();
        let mut app = Self::open(
            ctx,
            prefs,
            std::mem::take(&mut self.detected_volumes),
            std::mem::take(&mut self.sapp_detected_ports),
        );
        std::mem::swap(&mut app.drive_scan, &mut self.drive_scan);
        app.drives_unanswered = self.drives_unanswered;
        std::mem::swap(&mut app.port_scan, &mut self.port_scan);
        app.prefs_dirty = fresh;
        app.stale_notes = std::mem::take(&mut self.stale_notes);
        let open = app.open_write();
        app.unfinished_write = open.is_some();
        app.show_note(open.as_ref());
        app.restore_inputs(ctx);
        *self = app;
    }

    /// Check remembered files that still exist, or look for them nearby.
    fn restore_inputs(&mut self, ctx: &egui::Context) {
        let mut restored = Vec::new();
        for (slot, label) in [
            (ProbeSlot::Stock, t("Stock FW")),
            (ProbeSlot::Stream, "XOR Stream"),
            (ProbeSlot::K8, "K8 Suffix"),
            (ProbeSlot::KeyJson, "Key JSON"),
        ] {
            let input = self.input_mut(slot);
            if !input.path.is_empty() && Path::new(input.path.trim()).exists() {
                self.trigger_classify_slot(ctx, slot);
                restored.push(label);
            } else {
                input.path.clear();
            }
        }
        if !restored.is_empty() {
            self.status_hint = Some((
                true,
                fill(
                    "Files from last time are selected again: {}.",
                    &[&restored.join(", ")],
                ),
            ));
        }
        if self.stock.path.trim().is_empty() {
            self.find_nearby(ctx);
        }
    }

    pub(super) fn from_prefs(
        cc: &eframe::CreationContext<'_>,
        saved: UserPrefs,
        detected_volumes: Vec<DetectedVolume>,
        sapp_detected_ports: Vec<String>,
    ) -> Self {
        Self::open(&cc.egui_ctx, saved, detected_volumes, sapp_detected_ports)
    }

    fn open(
        ctx: &egui::Context,
        saved: UserPrefs,
        detected_volumes: Vec<DetectedVolume>,
        sapp_detected_ports: Vec<String>,
    ) -> Self {
        // A navigation pass can introduce a dock whose wrapped height is only
        // known after layout. Allow that measurement and a final paint pass.
        ctx.options_mut(|o| o.max_passes = 3.try_into().unwrap());
        theme::locale::init(ctx, &saved.language);
        let dark_mode = saved.dark_mode;
        theme::apply_theme(ctx, dark_mode);
        motion::set_reduce_motion(ctx, saved.reduce_motion);
        let (lib_info, lib_load_error) = match embedded_library_info() {
            Ok(info) => (info, None),
            Err(e) => (fallback_lib_info(), Some(e.to_string())),
        };

        let valid_opt_set: BTreeSet<_> = lib_info
            .banks
            .iter()
            .filter(|b| !b.required)
            .map(|b| b.id.clone())
            .collect();
        let mut selected_optional_banks: BTreeSet<String> = match saved.selected_optional_banks {
            Some(list) => {
                let saved_set: BTreeSet<String> = list.into_iter().collect();
                let mut restored_set: BTreeSet<String> = saved_set
                    .iter()
                    .filter(|id| valid_opt_set.contains(*id))
                    .cloned()
                    .collect();

                // Migrate legacy bank IDs from earlier layouts into the current grouped banks.
                let legacy_map: &[(&str, &[&str])] = &[
                    ("core-shooting-log", &["photo-shooting", "video-log"]),
                    ("sub1s-interval", &["photo-shooting"]),
                    ("noncpu-mf-assist", &["focus-lens"]),
                    ("focus-box-color", &["focus-lens"]),
                    ("delete-button", &["controls-picctrl"]),
                    ("hide-creative20", &["controls-picctrl"]),
                    ("cloud-picctrl", &["controls-picctrl"]),
                    ("auto-unlock", &["controls-picctrl"]),
                ];
                for &(old_id, new_ids) in legacy_map {
                    if saved_set.contains(old_id) {
                        for &new_id in new_ids {
                            if valid_opt_set.contains(new_id) {
                                restored_set.insert(new_id.to_string());
                            }
                        }
                    }
                }

                // Auto-enable brand-new banks introduced after the user's last saved prefs,
                // unless the user already knew about the bank (or its legacy predecessor).
                // Special case: `focus-spoof` was split out of `focus-lens` in v0.5.3, so if the
                // user already knew about `focus-lens` (v0.5.1/v0.5.2), inherit `focus-lens`'s
                // saved ON/OFF choice instead of silently forcing `focus-spoof` ON.
                match saved.known_optional_banks {
                    Some(known) => {
                        let known_set: BTreeSet<String> = known.into_iter().collect();
                        let mut known_or_migrated = known_set.clone();
                        for &(old_id, new_ids) in legacy_map {
                            if known_set.contains(old_id) {
                                for &new_id in new_ids {
                                    known_or_migrated.insert(new_id.to_string());
                                }
                            }
                        }
                        if known_set.contains("focus-lens")
                            && !known_set.contains("focus-spoof")
                            && valid_opt_set.contains("focus-spoof")
                        {
                            if restored_set.contains("focus-lens") {
                                restored_set.insert("focus-spoof".to_string());
                            }
                            known_or_migrated.insert("focus-spoof".to_string());
                        }
                        for id in &valid_opt_set {
                            if !known_or_migrated.contains(id) {
                                restored_set.insert(id.clone());
                            }
                        }
                    }
                    None => {
                        if saved_set.contains("core-shooting-log")
                            && [
                                "delete-button",
                                "cloud-picctrl",
                                "sub1s-interval",
                                "af-models",
                            ]
                            .iter()
                            .all(|id| saved_set.contains(*id))
                        {
                            restored_set = valid_opt_set.clone();
                        }
                    }
                }
                restored_set
            }
            None => valid_opt_set.clone(),
        };

        let mut af_selection = saved
            .af_selection
            .unwrap_or_else(AfModelSelection::default_recommended);
        if zf_repacker_core::modlib::validate_af_selection(&af_selection).is_err() {
            af_selection = AfModelSelection::default_recommended();
        }

        if !selected_optional_banks.contains(AF_BANK_ID) {
            af_selection = AfModelSelection::all_stock();
        } else if !af_selection.any_non_stock() {
            selected_optional_banks.remove(AF_BANK_ID);
        }

        let wifi_region = saved
            .wifi_region
            .filter(|r| validate_wifi_region(r).is_ok())
            .unwrap_or_else(|| default_wifi_region().into());

        let mod_target_version = saved
            .mod_target_version
            .filter(|v| validate_updatable_c301_version(v).is_ok())
            .unwrap_or_else(|| "03.01.02".to_string());

        let (probe_tx, probe_rx) = mpsc::channel();

        let (sapp_bundle, sapp_bundle_error) = match locate_sapp_bundle() {
            Ok(b) => (Some(b), None),
            Err(e) => (None, Some(e)),
        };
        let sapp_backup_dir = portable_path(Path::new(&saved.sapp_backup_dir));
        let sapp_images = scan_backups(&expand_tilde_path(&sapp_backup_dir));
        let sapp_stock_eg_path = saved.sapp_stock_eg_path.clone();
        let sapp_eg_version = saved
            .sapp_eg_version
            .filter(|v| v == "03.01.00" || v == "03.01.02")
            .unwrap_or_else(|| "03.01.00".to_string());

        Self {
            tab: ActiveTab::ModStudio,
            last_install_tab: ActiveTab::SappFlash,
            lib_info: std::rc::Rc::new(lib_info),
            lib_load_error,

            probe_tx,
            probe_rx,
            nearby_scanning: false,

            status_hint: None,
            displayed_hint: None,

            agreed: true,
            folder_chosen: true,
            folder_error: None,
            close_ask: None,
            close_sure: false,
            allow_close: false,
            unfinished_write: false,
            settings_open: None,
            older_note: None,
            write_open: false,
            boot_alarm: false,
            boot_sure: false,
            last_note_look: std::time::Instant::now(),
            earlier_write: None,
            stale_notes: vec![],
            recheck: None,
            outside_differs: false,
            refused_eg: None,
            recovery_record: None,
            prefs_dirty: false,
            reduce_motion: saved.reduce_motion,
            dark_mode,

            stock: FileInput {
                path: saved.stock_path,
                ..Default::default()
            },

            key_mode: saved.key_mode,
            key_entry_mode: match saved.key_mode {
                KeyMaterialMode::KeyJson => KeyEntryMode::KeyJsonFile,
                KeyMaterialMode::StreamAndK8 => KeyEntryMode::StreamAndK8Files,
            },
            stream: FileInput {
                path: saved.stream_path,
                ..Default::default()
            },

            k8: FileInput {
                path: saved.k8_path,
                ..Default::default()
            },

            key_json: FileInput {
                path: saved.key_json_path,
                ..Default::default()
            },

            manual_aes_key: String::new(),
            manual_ctr_iv: String::new(),
            manual_k8_hex: String::new(),
            manual_keys_visible: false,
            key_validation: KeyValidationUiState::Idle,
            key_validation_gen: 0,

            selected_optional_banks,
            expanded_banks: BTreeSet::new(),
            af_selection,
            wifi_region_on: saved.wifi_region_on,
            wifi_region,
            mod_target_version,
            mod_stage_sd_target: String::new(),
            drive_ask: None,

            mod_build: BuildState::default(),
            eg_build: BuildState::default(),
            build_fw_custom_eg: false,
            eg: FileInput {
                path: String::new(),
                ..Default::default()
            },
            fix_eg_crc: false,

            custom_version: "03.01.02".into(),

            detected_volumes,
            drive_scan: Scan::new(detect_removable_volumes),
            drives_unanswered: false,
            port_scan: Scan::new(detect_usb_sapp_ports),
            repaint: ctx.clone(),

            sapp_bundle,
            sapp_bundle_error,
            sapp_backup_dir,
            sapp_images,
            sapp_stock_eg_path,
            sapp_recovery: None,
            sapp_pick: None,
            recovery_modded: false,
            recovery_erased: false,
            unusable_eg: None,
            unknown_models: vec![],
            keep_unknown_models: false,
            sapp_card: None,
            card_format: None,
            gpt_open: false,
            usb_step: UsbStep::Card,
            camera_works: false,
            sapp_backup: None,
            sapp_verified: false,
            sha_check: None,
            sapp_final: false,
            image_works: (false, false),
            fw_copy_review: false,
            sd_backup_ask: false,
            sd_backup_asked: false,
            sapp_recovery_mode: false,
            snor_mode: false,
            sapp_snor: None,
            snor_pick: None,
            snor_unclear: None,
            snor_caution: None,
            sapp_tty_override: String::new(),
            sapp_eg_version,
            sapp_preflight: None,
            sapp_writing: None,
            sapp_review: None,
            sapp_confirmed: false,
            sapp_job: None,
            sapp_detected_ports,
            sapp_last_port_scan: std::time::Instant::now(),
            sapp_probed_tty: None,
            sapp_probed_version: None,
        }
    }

    pub fn patch_num(&self) -> u8 {
        validate_updatable_c301_version(self.build_version())
            .expect("patch validated on load and edit")
    }

    pub fn set_patch_num(&mut self, patch: u8) {
        if let Ok(version) = format_c301_patch_version(patch) {
            if self.build_fw_custom_eg {
                self.custom_version = version;
            } else {
                self.mod_target_version = version;
                self.mark_prefs_changed();
            }
        }
    }

    pub fn is_unmodded_stock_eg(&self) -> bool {
        match self.eg.class.as_ref().map(|c| &c.kind) {
            Some(DetectedFileKind::CandidateEg { sha256, .. }) => {
                sha256 == STOCK_EG_SHA256 || sha256 == STOCK_EG_PAYLOAD_SHA256
            }
            _ => false,
        }
    }

    /// Builds go into the chosen folder, too.
    pub fn resolved_output_parent(&self) -> PathBuf {
        expand_tilde_path(&self.sapp_backup_dir).join("builds")
    }

    pub fn assign_key_file_auto(&mut self, ctx: &egui::Context, path: PathBuf) {
        let (class, sibling) = classify_input(&path);
        self.accept_picked_file(ctx, class, sibling);
    }

    fn accept_picked_file(
        &mut self,
        ctx: &egui::Context,
        class: PathClassification,
        sibling: Option<SiblingKeyHint>,
    ) {
        let slot = match class.kind {
            DetectedFileKind::XorBodyStream => ProbeSlot::Stream,
            DetectedFileKind::DigestSuffixK8 => ProbeSlot::K8,
            _ => ProbeSlot::KeyJson,
        };
        self.key_mode = if slot == ProbeSlot::KeyJson {
            KeyMaterialMode::KeyJson
        } else {
            KeyMaterialMode::StreamAndK8
        };
        self.key_entry_mode = if slot == ProbeSlot::KeyJson {
            KeyEntryMode::KeyJsonFile
        } else {
            KeyEntryMode::StreamAndK8Files
        };
        self.accept_input(ctx, slot, class, sibling);
    }

    pub fn invalidate_key_validation(&mut self) {
        self.key_validation_gen = self.key_validation_gen.wrapping_add(1);
        self.key_validation = KeyValidationUiState::Idle;
    }

    pub fn set_key_entry_mode(&mut self, mode: KeyEntryMode) {
        if self.key_entry_mode == mode {
            return;
        }
        self.key_entry_mode = mode;
        match mode {
            KeyEntryMode::KeyJsonFile | KeyEntryMode::ManualHex => {
                self.key_mode = KeyMaterialMode::KeyJson;
            }
            KeyEntryMode::StreamAndK8Files => {
                self.key_mode = KeyMaterialMode::StreamAndK8;
            }
        }
        self.invalidate_key_validation();
        if mode != KeyEntryMode::ManualHex {
            self.mark_prefs_changed();
        }
    }

    pub fn start_key_validation(&mut self, ctx: &egui::Context) {
        if !self.is_stock_ready() {
            return;
        }
        let Some(key_input) = self.current_key_input() else {
            return;
        };
        self.key_validation_gen = self.key_validation_gen.wrapping_add(1);
        let gen_id = self.key_validation_gen;
        self.key_validation = KeyValidationUiState::Running;
        let stock_path = PathBuf::from(self.stock.path.trim());
        let tx = self.probe_tx.clone();
        let repaint = ctx.clone();
        thread::spawn(move || {
            let result = validate_key_material(&key_input, &stock_path).map_err(|e| e.to_string());
            let _ = tx.send(ProbeWorkerMsg::KeyValidated { gen_id, result });
            repaint.request_repaint();
        });
    }

    pub fn active_key_summary(&self) -> String {
        match self.key_entry_mode {
            KeyEntryMode::ManualHex => "AES-256 + CTR IV + K8 (in-memory)".into(),
            KeyEntryMode::KeyJsonFile => Path::new(self.key_json.path.trim())
                .file_name()
                .map(|s| s.to_string_lossy().into_owned())
                .unwrap_or_else(|| "zf-c301-key.json".into()),
            KeyEntryMode::StreamAndK8Files => "Stream + K8 paired".into(),
        }
    }

    fn scrub_manual_keys(&mut self) {
        // SAFETY: zeroing bytes to 0x00 leaves valid UTF-8 before clearing.
        for s in [
            &mut self.manual_aes_key,
            &mut self.manual_ctr_iv,
            &mut self.manual_k8_hex,
        ] {
            unsafe {
                for b in s.as_bytes_mut() {
                    std::ptr::write_volatile(b, 0);
                }
            }
            s.clear();
        }
        std::sync::atomic::compiler_fence(std::sync::atomic::Ordering::SeqCst);
    }

    pub fn clear_key_inputs(&mut self) {
        for slot in [ProbeSlot::KeyJson, ProbeSlot::Stream, ProbeSlot::K8] {
            self.clear_slot(slot);
        }
        self.scrub_manual_keys();
        self.invalidate_key_validation();
        self.mark_prefs_changed();
    }

    pub fn mark_prefs_changed(&mut self) {
        self.prefs_dirty = true;
    }

    fn flush_prefs(&mut self) {
        // Without a folder there is nowhere to save: never write into the current directory.
        if !self.folder_chosen
            || self.sapp_backup_dir.trim().is_empty()
            || !std::mem::take(&mut self.prefs_dirty)
        {
            return;
        }
        let prefs = UserPrefs {
            stock_path: self.stock.path.trim().to_string(),
            key_mode: self.key_mode,
            stream_path: self.stream.path.trim().to_string(),
            k8_path: self.k8.path.trim().to_string(),
            key_json_path: self.key_json.path.trim().to_string(),
            dark_mode: self.dark_mode,
            language: theme::locale::tag().into(),
            selected_optional_banks: Some(self.selected_optional_banks.iter().cloned().collect()),
            known_optional_banks: Some(
                self.lib_info
                    .banks
                    .iter()
                    .filter(|b| !b.required)
                    .map(|b| b.id.clone())
                    .collect(),
            ),
            af_selection: Some(self.af_selection.clone()),
            wifi_region_on: self.wifi_region_on,
            wifi_region: Some(self.wifi_region.clone()),
            mod_target_version: Some(self.mod_target_version.trim().to_string()),
            reduce_motion: self.reduce_motion,
            sapp_backup_dir: self.sapp_backup_dir.trim().to_string(),
            sapp_stock_eg_path: self.sapp_stock_eg_path.trim().to_string(),
            sapp_eg_version: Some(self.sapp_eg_version.clone()),
        };
        if let Err(error) = save_prefs(&expand_tilde_path(&self.sapp_backup_dir), &prefs) {
            self.status_hint = Some((
                false,
                format!("{} · {error}", t("Could not save preferences")),
            ));
        }
    }

    // =========================================================================
    // Mod Studio & AF Model Helpers
    // =========================================================================

    pub fn selected_optional_banks_vec(&self) -> Vec<String> {
        self.selected_optional_banks.iter().cloned().collect()
    }

    pub fn resolve_current_banks(&self) -> Option<ResolvedBankSelection> {
        resolve_bank_selection(&self.selected_optional_banks_vec())
            .and_then(|r| r.with_wifi_region(self.active_wifi_region().as_deref()))
            .ok()
    }

    /// The region to write, or `None` while the patch is off.
    pub fn active_wifi_region(&self) -> Option<String> {
        self.wifi_region_on.then(|| self.wifi_region.clone())
    }

    /// Active AF model weight footprint in bytes across the 7 NOR slots.
    pub fn active_af_bytes(&self) -> usize {
        if !self.selected_optional_banks.contains(AF_BANK_ID) {
            return 0;
        }
        self.lib_info
            .af_slots
            .iter()
            .map(|slot| {
                let vid = self.af_selection.variant_for(&slot.id);
                slot.variants
                    .iter()
                    .find(|v| v.id == vid)
                    .map(|v| v.bytes_patched)
                    .unwrap_or(0)
            })
            .sum()
    }

    pub fn active_af_slot_count(&self) -> usize {
        if !self.selected_optional_banks.contains(AF_BANK_ID) {
            return 0;
        }
        self.lib_info
            .af_slots
            .iter()
            .filter(|s| self.af_selection.variant_for(&s.id) != "stock")
            .count()
    }

    /// Total effective patch footprint in bytes reflecting exact chosen banks + per-slot AF variants.
    pub fn effective_mod_footprint_bytes(&self, resolved: Option<&ResolvedBankSelection>) -> usize {
        let Some(resolved) = resolved else {
            return 0;
        };
        if self.selected_optional_banks.contains(AF_BANK_ID) {
            let af_bank_default = self
                .lib_info
                .banks
                .iter()
                .find(|b| b.id == AF_BANK_ID)
                .map(|b| b.invariant_bytes)
                .unwrap_or(0);
            resolved
                .total_changed_bytes
                .saturating_sub(af_bank_default)
                .saturating_add(self.active_af_bytes())
        } else {
            resolved.total_changed_bytes
        }
    }

    pub fn set_af_slot_variant(&mut self, slot_id: &str, variant_id: &str) {
        self.af_selection.set(slot_id, variant_id);
        self.sync_af_bank();
    }

    pub fn apply_af_preset(&mut self, preset: AfModelSelection) {
        self.af_selection = preset;
        self.sync_af_bank();
    }

    fn sync_af_bank(&mut self) {
        if self.af_selection.any_non_stock() {
            self.selected_optional_banks.insert(AF_BANK_ID.to_string());
        } else {
            self.selected_optional_banks.remove(AF_BANK_ID);
        }
        self.mark_prefs_changed();
    }

    pub fn toggle_optional_bank(&mut self, bank_id: &str, enabled: bool) {
        debug_assert_ne!(bank_id, AF_BANK_ID);
        if enabled {
            self.selected_optional_banks.insert(bank_id.to_string());
        } else {
            self.selected_optional_banks.remove(bank_id);
        }
        self.mark_prefs_changed();
    }

    pub fn current_key_input(&self) -> Option<KeyMaterialInput> {
        if !self.is_keys_ready() {
            return None;
        }
        Some(match self.key_entry_mode {
            KeyEntryMode::StreamAndK8Files => KeyMaterialInput::StreamAndK8 {
                stream_path: PathBuf::from(self.stream.path.trim()),
                k8_path: PathBuf::from(self.k8.path.trim()),
            },
            KeyEntryMode::KeyJsonFile => KeyMaterialInput::KeyJson {
                json_path: PathBuf::from(self.key_json.path.trim()),
            },
            KeyEntryMode::ManualHex => KeyMaterialInput::InlineAes256Ctr {
                aes_key_hex: InlineKeyHex::new(self.manual_aes_key.trim().to_owned()),
                ctr_iv_hex: InlineKeyHex::new(self.manual_ctr_iv.trim().to_owned()),
                digest_suffix_hex: InlineKeyHex::new(self.manual_k8_hex.trim().to_owned()),
            },
        })
    }

    pub fn selected_sd_volume(&self) -> Option<&DetectedVolume> {
        let target = self.mod_stage_sd_target.trim();
        if target.is_empty() {
            return None;
        }
        self.detected_volumes
            .iter()
            .find(|v| v.path == Path::new(target))
    }

    /// A clicked drive is not used yet. The user must confirm it first.
    pub fn ask_drive(&mut self, path: &Path) {
        self.drive_ask = self.detected_volumes.iter().find(|v| v.path == path).cloned();
    }

    pub fn confirm_drive(&mut self) {
        let Some(volume) = self.drive_ask.take() else {
            return;
        };
        if volume.still_mounted() {
            self.mod_stage_sd_target = volume.path.display().to_string();
        } else {
            self.refresh_sd_volumes();
            self.status_hint = Some((
                false,
                t("Drive changed or unavailable. Refresh drives and select it again.").into(),
            ));
        }
    }

    /// Ask for the drives again. The last list stays until the answer is here.
    pub fn refresh_sd_volumes(&mut self) {
        if matches!(self.sapp_review, Some(Review::Stage(_) | Review::Format(..))) {
            self.invalidate_review();
        }
        self.drive_ask = None;
        if self.drive_scan.running() {
            self.drive_scan.again = true;
        } else {
            self.drive_scan.start(&self.repaint, |_| true);
        }
    }

    /// The choice only survives if the very same drive is still there. An answer can be
    /// older than the choice, so the drive itself has the last word.
    /// Without an answer the list stays too, but no card on it counts as chosen.
    fn show_volumes(&mut self, found: Option<Vec<DetectedVolume>>) {
        self.drives_unanswered = found.is_none();
        let Some(mut found) = found else {
            if matches!(self.sapp_review, Some(Review::Stage(_) | Review::Format(..))) {
                self.invalidate_review();
            }
            self.drive_ask = None;
            if self.selected_sd_volume().is_some() {
                self.status_hint = Some((
                    false,
                    t("Drive changed or unavailable. Refresh drives and select it again.").into(),
                ));
                self.mod_stage_sd_target.clear();
            }
            self.sapp_card = None;
            return;
        };
        // A card without a readable format is known by its device alone, and the
        // next card in the reader can get the same one.
        let listed = |drive: &DetectedVolume| {
            found.iter().any(|v| {
                v.path == drive.path
                    && v.mount_id == drive.mount_id
                    && (v.readable() || v.capacity_bytes == drive.capacity_bytes)
            })
        };
        // An open question must not confirm a card that is gone.
        if self.drive_ask.as_ref().is_some_and(|v| !listed(v) && !(v.readable() && v.still_mounted())) {
            self.drive_ask = None;
        }
        if let Some(chosen) = self.selected_sd_volume().cloned() {
            if !listed(&chosen) {
                if chosen.readable() && chosen.still_mounted() {
                    found.retain(|v| v.path != chosen.path);
                    found.push(chosen);
                } else {
                    if matches!(self.sapp_review, Some(Review::Stage(_) | Review::Format(..))) {
                        self.invalidate_review();
                    }
                    self.mod_stage_sd_target.clear();
                }
            }
        }
        self.detected_volumes = found;
        self.sapp_card = None;
        // The open format window warns about photos on the card.
        if matches!(self.sapp_review, Some(Review::Format(..))) {
            self.check_selected_card();
        }
    }

    pub fn can_stage(&self) -> bool {
        self.selected_sd_volume().is_some_and(|v| v.path.is_dir())
    }
    // =========================================================================
    // Slot Classification & Auto-Detection
    // =========================================================================

    fn input_mut(&mut self, slot: ProbeSlot) -> &mut FileInput {
        match slot {
            ProbeSlot::Stock => &mut self.stock,
            ProbeSlot::Eg => &mut self.eg,
            ProbeSlot::Stream => &mut self.stream,
            ProbeSlot::K8 => &mut self.k8,
            ProbeSlot::KeyJson => &mut self.key_json,
        }
    }

    fn accept_input(
        &mut self,
        ctx: &egui::Context,
        slot: ProbeSlot,
        class: PathClassification,
        sibling: Option<SiblingKeyHint>,
    ) {
        self.input_mut(slot).accept(class);
        if slot != ProbeSlot::Eg {
            self.invalidate_key_validation();
            self.mark_prefs_changed();
        }
        let Some(hint) = sibling else {
            return;
        };
        let target = match (slot, hint.target_slot) {
            (ProbeSlot::Stream, SiblingKeySlot::DigestSuffixK8) => ProbeSlot::K8,
            (ProbeSlot::K8, SiblingKeySlot::XorBodyStream) => ProbeSlot::Stream,
            _ => return,
        };
        let input = self.input_mut(target);
        if input.path.trim().is_empty() {
            input.path = hint.path.display().to_string();
            self.trigger_classify_slot(ctx, target);
            self.status_hint = Some((true, fill("Also selected {}", &[&hint.file_name])));
        }
    }

    pub fn trigger_classify_slot(&mut self, ctx: &egui::Context, slot: ProbeSlot) {
        if matches!(
            slot,
            ProbeSlot::Stock | ProbeSlot::KeyJson | ProbeSlot::Stream | ProbeSlot::K8
        ) {
            self.invalidate_key_validation();
        }
        let input = self.input_mut(slot);
        input.invalidate();
        let gen_id = input.generation;
        if input.path.trim().is_empty() {
            return;
        }
        input.probing = true;
        let path = PathBuf::from(input.path.trim());
        let tx = self.probe_tx.clone();
        let repaint = ctx.clone();
        thread::spawn(move || {
            let (classification, sibling) = classify_input(&path);
            let _ = tx.send(ProbeWorkerMsg::SlotClassified {
                slot,
                gen_id,
                classification,
                sibling,
            });
            repaint.request_repaint();
        });
    }

    fn find_nearby(&mut self, ctx: &egui::Context) {
        if self.nearby_scanning {
            return;
        }
        let mut anchors = Vec::new();
        for s in [
            &self.stock.path,
            &self.eg.path,
            &self.stream.path,
            &self.k8.path,
            &self.key_json.path,
        ] {
            let t = s.trim();
            if !t.is_empty() {
                anchors.push(PathBuf::from(t));
            }
        }
        anchors.push(expand_tilde_path(&self.sapp_backup_dir));
        if let Ok(cwd) = std::env::current_dir() {
            if cwd != Path::new("/") {
                anchors.push(cwd);
            }
        }
        if let Ok(exe) = std::env::current_exe() {
            let mut cur = exe.parent();
            for _ in 0..7 {
                if let Some(dir) = cur {
                    if dir != Path::new("/") && !anchors.contains(&dir.to_path_buf()) {
                        anchors.push(dir.to_path_buf());
                    }
                    cur = dir.parent();
                } else {
                    break;
                }
            }
        }

        self.nearby_scanning = true;
        let tx = self.probe_tx.clone();
        let repaint = ctx.clone();
        thread::spawn(move || {
            let discovered = auto_discover_nearby_inputs(&anchors);
            let _ = tx.send(ProbeWorkerMsg::NearbyDiscovered(discovered));
            repaint.request_repaint();
        });
    }

    pub fn move_eg_to_stock(&mut self, ctx: &egui::Context) {
        let path = self.eg.path.trim().to_owned();
        self.clear_matching_other_slot(&path, ProbeSlot::Stock);
        self.stock.path = path;
        self.trigger_classify_slot(ctx, ProbeSlot::Stock);
        self.status_hint = Some((
            true,
            t("Auto-fixed: routed Stock FW into Stock slot.").into(),
        ));
    }

    pub fn use_stock_as_key_file(&mut self, ctx: &egui::Context) {
        self.key_json.path = self.stock.path.trim().to_owned();
        self.clear_slot(ProbeSlot::Stock);
        self.key_mode = KeyMaterialMode::KeyJson;
        self.key_entry_mode = KeyEntryMode::KeyJsonFile;
        self.trigger_classify_slot(ctx, ProbeSlot::KeyJson);
        self.status_hint = Some((true, t("Auto-fixed: switched Key Mode to Key JSON.").into()));
    }

    pub fn clear_slot(&mut self, slot: ProbeSlot) {
        if slot != ProbeSlot::Eg {
            self.invalidate_key_validation();
        }
        self.mark_prefs_changed();
        let input = self.input_mut(slot);
        input.path.clear();
        input.invalidate();
    }

    fn clear_matching_other_slot(&mut self, path_str: &str, keep: ProbeSlot) {
        for slot in [
            ProbeSlot::Stock,
            ProbeSlot::Eg,
            ProbeSlot::Stream,
            ProbeSlot::K8,
            ProbeSlot::KeyJson,
        ] {
            if slot == keep {
                continue;
            }
            if self.input_mut(slot).path.trim() == path_str {
                self.clear_slot(slot);
            }
        }
    }

    pub fn is_stock_ready(&self) -> bool {
        matches!(
            self.stock.class.as_ref().map(|c| &c.kind),
            Some(DetectedFileKind::StockC301Package {
                rev32_ok: true,
                lcg_tail_ok: true,
                ..
            })
        )
    }

    pub fn is_eg_ready(&self) -> bool {
        if self.is_unmodded_stock_eg() {
            return false;
        }
        matches!(
            self.eg.class.as_ref().map(|c| &c.kind),
            Some(DetectedFileKind::CandidateEg { .. })
        ) && validate_updatable_c301_version(self.build_version()).is_ok()
    }

    pub fn is_keys_ready(&self) -> bool {
        match self.key_entry_mode {
            KeyEntryMode::StreamAndK8Files => {
                matches!(
                    self.stream.class.as_ref().map(|c| &c.kind),
                    Some(DetectedFileKind::XorBodyStream)
                ) && matches!(
                    self.k8.class.as_ref().map(|c| &c.kind),
                    Some(DetectedFileKind::DigestSuffixK8)
                )
            }
            KeyEntryMode::KeyJsonFile => matches!(
                self.key_json.class.as_ref().map(|c| &c.kind),
                Some(DetectedFileKind::KeyJson)
            ),
            KeyEntryMode::ManualHex => {
                is_valid_hex_len(&self.manual_aes_key, 32)
                    && is_valid_hex_len(&self.manual_ctr_iv, 16)
                    && is_valid_hex_len(&self.manual_k8_hex, 8)
            }
        }
    }

    pub fn key_block_reason(&self) -> Option<&'static str> {
        match &self.key_validation {
            KeyValidationUiState::Running => Some(t("CHECKING...")),
            KeyValidationUiState::Done(Ok(report)) if report.passed => None,
            KeyValidationUiState::Done(_) => Some("KEY FAIL"),
            KeyValidationUiState::Idle => None,
        }
    }

    // A failed validation may be retried, but must never enable Build or Stage.
    pub fn keys_allow_build(&self) -> bool {
        self.is_keys_ready() && self.key_block_reason().is_none()
    }

    pub fn running_build(&self) -> Option<(&'static str, &BuildState)> {
        if self.mod_build.running() {
            Some((t("Selected mod banks"), &self.mod_build))
        } else if self.eg_build.running() {
            Some((t("Custom .eg.bin"), &self.eg_build))
        } else {
            None
        }
    }

    pub fn build_version(&self) -> &str {
        if self.build_fw_custom_eg {
            &self.custom_version
        } else {
            &self.mod_target_version
        }
    }

    pub fn can_build(&self, valid_banks: bool) -> bool {
        self.running_build().is_none()
            && !self.is_sapp_running()
            && self.is_stock_ready()
            && self.keys_allow_build()
            && if self.build_fw_custom_eg {
                self.is_eg_ready()
            } else {
                valid_banks
                    && self.lib_load_error.is_none()
                    && validate_updatable_c301_version(self.build_version()).is_ok()
            }
    }

    pub fn start_build(&mut self, ctx: &egui::Context, also_stage: bool, valid_banks: bool) {
        if !self.can_build(valid_banks) {
            return;
        }
        let Some(key_material) = self.current_key_input() else {
            return;
        };
        let custom = self.build_fw_custom_eg;
        let version = self.build_version().to_owned();
        let parent = self.resolved_output_parent();
        if let Err(error) = std::fs::create_dir_all(&parent) {
            self.status_hint = Some((false, format!("{} · {error}", portable_path(&parent))));
            return;
        }
        let output_dir = suggest_fresh_output_dir(Some(&parent), Some(&version), None);
        let stock_package_path = PathBuf::from(self.stock.path.trim());
        let changed = t("Drive changed or unavailable. Refresh drives and select it again.");
        let sd_target = if also_stage {
            if !self.can_stage() {
                return;
            }
            self.selected_sd_volume().cloned()
        } else {
            None
        };
        let candidate_eg_path = PathBuf::from(self.eg.path.trim());
        let fix_eg_crc = self.fix_eg_crc;
        let selected_banks = self.selected_optional_banks_vec();
        let af_selection = self.af_selection.clone();
        let wifi_region = self.active_wifi_region();
        let (tx, rx) = mpsc::channel();
        let state = if custom {
            &mut self.eg_build
        } else {
            &mut self.mod_build
        };
        *state = BuildState {
            rx: Some(rx),
            started: Some(std::time::Instant::now()),
            staging: None,
            progress: 0.,
            label: t("Building & Verifying...").into(),
            result: None,
        };

        let repaint = ctx.clone();
        thread::spawn(move || {
            // A copy to a card must not nap on a Mac.
            let _awake = (cfg!(target_os = "macos") && sd_target.is_some())
                .then(crate::platform::AwakeGuard::acquire);
            let progress = |ev| {
                let _ = tx.send(BuildMessage::Progress(ev));
            };
            let backup_dir = output_dir.join("sd-backup");
            let result = if custom {
                let req = RepackRequest {
                    stock_package_path,
                    candidate_eg_path,
                    key_material,
                    version_mode: VersionMode::SetCoherent(version),
                    output_dir,
                    fix_eg_crc,
                };
                repack_package(&req, progress).map(|r| BuildReceipt {
                    version: r.receipt.candidate_version,
                    path: r.package_path,
                    hash: r.receipt.outputs.package.sha256,
                    stage: None,
                })
            } else {
                let req = BankBuildRequest {
                    stock_package_path,
                    mode: ModBuildMode::CustomWithKey,
                    target_version: version,
                    selected_banks,
                    af_selection,
                    wifi_region,
                    key_material: Some(key_material),
                    emit_eg: false,
                    output_dir,
                };
                build_banks(&req, progress).map(|r| BuildReceipt {
                    version: r.target_version,
                    path: r.output_package_path,
                    hash: r.package_sha256,
                    stage: None,
                })
            }
            .map_err(|e| e.to_string());
            let result = result.map(|mut receipt| {
                if let Some(target) = sd_target {
                    if !target.still_mounted() {
                        receipt.stage = Some(Err(changed.into()));
                        return receipt;
                    }
                    let req = StageSdRequest {
                        package_path: receipt.path.clone(),
                        sd_root: target.path,
                        backup_dir: Some(backup_dir),
                    };
                    receipt.stage = Some(
                        stage_package_to_sd_with_progress(&req, |stage, bytes| {
                            let _ = tx.send(BuildMessage::Staging(stage, bytes));
                        })
                        .map(|r| r.deployed_path)
                        .map_err(|e| e.to_string()),
                    );
                }
                receipt
            });
            let _ = tx.send(BuildMessage::Finished(result));
            repaint.request_repaint();
        });
    }

    fn poll_workers(&mut self, ctx: &egui::Context) {
        while let Ok(msg) = self.probe_rx.try_recv() {
            match msg {
                ProbeWorkerMsg::SlotClassified {
                    slot,
                    gen_id,
                    classification,
                    sibling,
                } => {
                    if self.input_mut(slot).generation == gen_id {
                        self.accept_input(ctx, slot, classification, sibling);
                    }
                }
                ProbeWorkerMsg::DroppedClassified { tab, items } => {
                    if !self.boot_alarm {
                        self.apply_dropped_classifications(ctx, tab, items);
                    }
                }
                ProbeWorkerMsg::NearbyDiscovered(d) => {
                    self.nearby_scanning = false;
                    let mut filled = Vec::new();
                    if self.stock.path.trim().is_empty() {
                        if let Some(p) = d.stock_package {
                            self.stock.path = p.display().to_string();
                            self.trigger_classify_slot(ctx, ProbeSlot::Stock);
                            filled.push(t("Stock FW"));
                        }
                    }
                    if self.eg.path.trim().is_empty() {
                        if let Some(p) = d.candidate_eg {
                            self.eg.path = p.display().to_string();
                            self.trigger_classify_slot(ctx, ProbeSlot::Eg);
                            filled.push(t("Candidate EG"));
                        }
                    }
                    if !self.is_keys_ready() {
                        if let Some(kj) = d.key_json {
                            if self.key_json.path.trim().is_empty()
                                && self.stream.path.trim().is_empty()
                            {
                                self.key_mode = KeyMaterialMode::KeyJson;
                                self.key_json.path = kj.display().to_string();
                                self.trigger_classify_slot(ctx, ProbeSlot::KeyJson);
                                filled.push("Key JSON");
                            }
                        }
                        if self.stream.path.trim().is_empty() {
                            if let Some(st) = d.xor_stream {
                                self.stream.path = st.display().to_string();
                                self.trigger_classify_slot(ctx, ProbeSlot::Stream);
                                filled.push("XOR Stream");
                            }
                        }
                        if self.k8.path.trim().is_empty() {
                            if let Some(k8) = d.k8_suffix {
                                self.k8.path = k8.display().to_string();
                                self.trigger_classify_slot(ctx, ProbeSlot::K8);
                                filled.push("K8 Suffix");
                            }
                        }
                    }
                    if !filled.is_empty() {
                        self.mark_prefs_changed();
                        self.status_hint = Some((
                            true,
                            fill(
                                "Auto-detected: {} ({} removable volume(s)).",
                                &[&filled.join(", "), &self.detected_volumes.len()],
                            ),
                        ));
                    }
                }
                ProbeWorkerMsg::KeyValidated { gen_id, result } => {
                    if gen_id == self.key_validation_gen {
                        self.key_validation = KeyValidationUiState::Done(result);
                    }
                }
            }
        }

        self.mod_build.poll();
        self.eg_build.poll();
        if let Some(found) = self.drive_scan.poll() {
            self.show_volumes(found.flatten());
            // Not `refresh_sd_volumes`: that would close what was opened since it was asked for.
            if std::mem::take(&mut self.drive_scan.again) {
                self.drive_scan.start(&self.repaint, |_| true);
            }
        }
        // No answer keeps the list. A camera job owns the port until it ends.
        if let Some(Some(Some(ports))) = self.port_scan.poll() {
            if !self.is_sapp_running() {
                self.show_ports(ports);
            }
        }

        let mut sapp_finished = false;
        let mut verify_next = false;
        let mut unusable = None;
        let mut with_settings = false;
        if let Some(job) = self.sapp_job.as_mut() {
            if let Some((kind, success)) = job.poll() {
                sapp_finished = true;
                if kind == SappJobKind::Probe && success {
                    self.sapp_probed_tty = job.detected_tty.take();
                    self.sapp_probed_version = job.detected_version.take();
                }
                match kind {
                    SappJobKind::StageSappLed if success => self.usb_step = UsbStep::Connect,
                    SappJobKind::Probe if success && self.usb_step == UsbStep::Connect => {
                        self.usb_step = if self.sapp_recovery_mode {
                            UsbStep::Write
                        } else {
                            UsbStep::Backup
                        };
                    }
                    SappJobKind::BackupOnly => {
                        self.sapp_backup = job.backup.take();
                        self.sapp_verified = false;
                        if self.sapp_backup.is_some() {
                            self.usb_step = UsbStep::Verify;
                            verify_next = true;
                        }
                    }
                    SappJobKind::VerifyBackup => self.sapp_verified = success,
                    // The camera no longer equals the backup once a write has started.
                    _ if kind.is_full_flash() && !job.nothing_written() => {
                        self.sapp_backup = None;
                        self.sapp_verified = false;
                    }
                    // The helper refused before the write, for example because the camera changed.
                    _ if kind.is_full_flash() && !success && job.rejection.is_none() => {
                        self.sapp_verified = false;
                        if !self.sapp_recovery_mode {
                            self.usb_step = UsbStep::Verify;
                        }
                    }
                    _ => {}
                }
                if kind.is_full_flash() || !success {
                    let writing = self.sapp_writing.take();
                    let plan = self.sapp_preflight.take().or(writing);
                    if kind.is_full_flash() {
                        with_settings = plan.as_ref().is_some_and(|p| p.snor.is_some());
                        self.recheck = plan
                            .as_ref()
                            .filter(|p| !success && p.snor.is_none() && p.source.path.is_file())
                            .filter(|_| job.all_written() || job.only_firmware_differs())
                            .zip(job.rest.take())
                            .map(|(p, rest)| Recheck { source: p.source.clone(), rest });
                    }
                    if let (Some(plan), Some(reason)) = (plan, job.rejection) {
                        self.refused_eg = Some(plan.source.path.clone());
                        unusable = Some((plan.source.path, reason));
                    }
                    if kind.is_full_flash()
                        || (kind != SappJobKind::StageSappLed && job.rejection.is_none())
                    {
                        self.sapp_probed_tty = None;
                        self.sapp_probed_version = None;
                    }
                }
                if success {
                    self.status_hint = Some(if job.unconfirmed() {
                        (
                            false,
                            t("Readback unconfirmed. Review the transfer log.").into(),
                        )
                    } else if kind == SappJobKind::StageSappLed {
                        (true, t("SAPPLED.BIN is on the card. Eject the card, then follow the three steps here.").into())
                    } else {
                        (true, fill("{} completed.", &[&t(kind.label())]))
                    });
                } else {
                    self.status_hint = Some((
                        false,
                        job.rejection
                            .map(|reason| t(reason).to_string())
                            .unwrap_or_else(|| {
                                fill("{} failed — inspect USB SAPP log.", &[&t(kind.label())])
                            }),
                    ));
                }
            }
        }
        if sapp_finished && self.sapp_job.as_ref().is_some_and(SappBackgroundJob::boot_changed) {
            self.boot_alarm = true;
            let mut note = self.open_write().unwrap_or(Note { settings: None, older: None, boot: true });
            note.boot = true;
            if let Err(error) = self.note_open_write(&note) {
                self.status_hint = Some((false, format!("{} · {error}", portable_path(&self.write_marker()))));
            }
        }
        // Another check would only find a difference outside the firmware again.
        if sapp_finished && self.sapp_job.as_ref().is_some_and(|j| j.final_difference() && !j.only_firmware_differs()) {
            self.recheck = None;
        }
        self.outside_differs |= sapp_finished && self.sapp_job.as_ref().is_some_and(SappBackgroundJob::outside_differs);
        if sapp_finished && self.sapp_job.as_ref().is_some_and(SappBackgroundJob::settings_differ) {
            // Only the advanced recovery repairs them. The note is as old as the write.
            let note = Note { settings: Some(written(&self.write_marker())), older: None, boot: false };
            let note = self.open_write().map_or(note.clone(), |earlier| earlier.and(note));
            if let Err(error) = self.note_open_write(&note) {
                // Known even if it could not be saved.
                self.show_note(Some(&note));
                self.status_hint = Some((false, format!("{} · {error}", portable_path(&self.write_marker()))));
            }
        }
        let flash = self.sapp_job.as_ref().filter(|j| j.kind.is_full_flash());
        let confirmed = self.write_finished();
        let untouched = flash.is_some_and(SappBackgroundJob::nothing_written);
        // Every block of the firmware, and of the settings if they were chosen too, was read
        // again and equals a checked file.
        let equal = self.sapp_recovery_mode
            && self.checked_write().is_some_and(|w| w.units == 0);
        if sapp_finished && (confirmed || equal) {
            self.recheck = None;
            with_settings |= equal && self.sapp_preflight.as_ref().is_some_and(|p| p.snor.is_some());
            // The firmware alone says nothing about half-written settings.
            if with_settings || self.settings_open.is_none() {
                self.forget_unfinished_write();
            }
        } else if sapp_finished && untouched {
            // An attempt that wrote nothing does not repair an earlier broken write.
            match self.earlier_write.clone() {
                // Without a new note the current one stays. It only asks for more.
                Some(note) => _ = self.note_open_write(&note),
                None => self.forget_unfinished_write(),
            }
        }
        if sapp_finished {
            self.sapp_images = scan_backups(&expand_tilde_path(&self.sapp_backup_dir));
        }

        // The comparison belongs to every backup, so it starts by itself.
        if verify_next {
            self.start_sapp_verify(ctx);
        }
        if let Some((path, reason)) = unusable {
            self.ask_for_original(&path, reason);
        }
        self.poll_card_format();
        if self.write_open && self.last_note_look.elapsed() >= std::time::Duration::from_millis(1500) {
            self.look_for_boot_alarm();
        }

        // Periodically refresh live USB SAPP serial port presence when not running a transfer
        if self.tab == ActiveTab::SappFlash
            && !self.is_sapp_running()
            && self.sapp_last_port_scan.elapsed() >= std::time::Duration::from_millis(1500)
        {
            self.refresh_sapp_usb_ports();
        }
    }

    /// The last job refused a firmware file, and another file is selected now.
    pub fn refusal_is_old(&self) -> bool {
        let file_fault = self.sapp_job.as_ref().and_then(|j| j.rejection)
            .is_some_and(|r| [NOT_REBUILT, DAMAGED, MODEL_LOST].contains(&r));
        let now = if self.sapp_recovery_mode {
            self.sapp_recovery.clone()
        } else {
            self.stock_source()
        };
        file_fault && now.is_some_and(|s| self.refused_eg.as_ref().is_some_and(|p| *p != s.path))
    }

    pub fn invalidate_review(&mut self) {
        self.close_review();
        self.sapp_preflight = None;
    }

    pub fn refresh_sapp_backup_status(&mut self) {
        self.invalidate_review();
        self.sapp_recovery = None;
        self.recheck = None;
        self.sapp_pick = None;
        self.sapp_snor = None;
        self.snor_pick = None;
        self.snor_unclear = None;
        self.sapp_images = scan_backups(&expand_tilde_path(&self.sapp_backup_dir));
    }

    pub fn selected_tty(&self) -> Option<&str> {
        let manual = self.sapp_tty_override.trim();
        if !manual.is_empty() {
            return Some(manual);
        }
        match self.sapp_detected_ports.as_slice() {
            [port] => Some(port),
            _ => None,
        }
    }

    pub fn probed(&self) -> bool {
        self.selected_tty().is_some_and(|tty| {
            let norm = crate::platform::normalize_tty(tty);
            self.sapp_probed_tty
                .as_deref()
                .map(crate::platform::normalize_tty)
                .as_deref()
                == Some(norm.as_str())
        })
    }

    pub fn reset_probe(&mut self) {
        self.invalidate_review();
        self.sapp_probed_tty = None;
        self.sapp_probed_version = None;
        self.camera_works = false;
    }

    /// Ask for the camera ports, unless a search runs already.
    pub fn refresh_sapp_usb_ports(&mut self) {
        let known = self.sapp_detected_ports.clone();
        self.port_scan.start(&self.repaint, move |found| {
            found.as_ref().is_some_and(|ports| *ports != known)
        });
        self.sapp_last_port_scan = std::time::Instant::now();
    }

    fn show_ports(&mut self, ports: Vec<String>) {
        if ports != self.sapp_detected_ports {
            self.reset_probe();
            self.sapp_detected_ports = ports;
        }
    }

    /// Before a write: the answer of this moment. Without one the check must run again.
    fn recheck_usb_ports(&mut self) {
        match crate::platform::usb_ports_now() {
            Some(ports) => self.show_ports(ports),
            None => {
                self.reset_probe();
                self.refresh_sapp_usb_ports();
            }
        }
    }

    pub fn is_sapp_running(&self) -> bool {
        self.sapp_job.as_ref().is_some_and(|j| j.running)
    }

    pub fn backup_folder_valid(&self) -> bool {
        let path = expand_tilde_path(&self.sapp_backup_dir);
        path.is_absolute() && (!path.exists() || path.is_dir())
    }

    pub fn select_stock_source(&mut self, path: Option<&Path>) {
        self.invalidate_review();
        if path.is_none() {
            self.unknown_models.clear();
            self.keep_unknown_models = false;
        }
        self.sapp_stock_eg_path = path.map(portable_path).unwrap_or_default();
        self.mark_prefs_changed();
    }

    /// Read a chosen file before accepting it. A wrong file keeps the earlier
    /// choice and tells the user which file to pick instead.
    pub fn pick_eg(&mut self, path: &Path) {
        let source = self
            .sapp_images
            .iter()
            .find(|e| e.path == path)
            .cloned()
            .unwrap_or(EgSource {
                path: path.into(),
                expected: None,
                capture: None,
            });
        // Recovery is no way around the backup: without a record of a camera,
        // only Nikon's original goes back.
        self.accept_eg(if self.sapp_recovery_mode && source.read_from_camera() {
            source
        } else {
            EgSource::stock(path.into())
        });
    }

    /// Recovery: write the chosen modded file as it is, or Nikon's original rebuilt from it.
    pub fn recover_original(&mut self, original: bool) {
        let Some(path) = self.sapp_recovery.as_ref().map(|s| s.path.clone()) else {
            return;
        };
        if original {
            self.accept_eg(EgSource::stock(path));
        } else {
            self.pick_eg(&path);
        }
    }

    fn accept_eg(&mut self, mut source: EgSource) {
        let record = source.read_from_camera().then(|| source.path.clone());
        self.unknown_models.clear();
        self.keep_unknown_models = false;
        let mut copy = source.snapshot();
        let erased = matches!(copy, Err(ERASED_CRC));
        if erased {
            // Nobody can say whether these bytes are whole. A rebuilt original proves itself.
            source = EgSource::stock(source.path);
            copy = source.snapshot();
        }
        let copy = copy.and_then(|copy| {
            let checked = copy.check_models(false);
            if checked.is_err() && !self.sapp_recovery_mode {
                // Leaving the AF model alone still works, so the file stays selected.
                self.unknown_models = copy.rebuilt_from.as_ref().map_or(vec![], |m| m.unknown_models.clone());
                self.select_stock_source(Some(&source.path));
            }
            checked.map(|()| copy)
        });
        self.sapp_pick = Some(match copy {
            Ok(copy) => {
                // A refused file leaves the earlier choice as it was.
                self.recovery_record = record;
                self.recovery_modded =
                    copy.member != STOCK_EG_SHA256 || copy.rebuilt_from.is_some();
                self.recovery_erased = erased;
                if let Some(modded) = &copy.rebuilt_from {
                    self.unknown_models.clone_from(&modded.unknown_models);
                }
                let text = match &copy.rebuilt_from {
                    Some(Modded { erased: true, .. }) => {
                        t("Nikon's original C 3.01 was rebuilt from this file, and its SHA-256 is correct.").into()
                    }
                    Some(Modded { version, release: Some(release), .. }) => fill(
                        "Modded firmware: exactly the release zf-mods {} (EG {}). Nikon's original C 3.01 was rebuilt from it, and its SHA-256 is correct.",
                        &[release, version],
                    ),
                    Some(Modded { version, release: None, .. }) => fill(
                        "Modded firmware with other mods (EG {}), checksum correct. Nikon's original C 3.01 was rebuilt from it, and its SHA-256 is correct.",
                        &[version],
                    ),
                    None if copy.member == STOCK_EG_SHA256 => {
                        t("Unmodified: the SHA-256 is exactly that of Nikon's original C 3.01.").into()
                    }
                    None => {
                        fill("File checked: {} · EG {}", &[&t("Custom EG"), &copy.version])
                    }
                };
                if self.sapp_recovery_mode {
                    self.invalidate_review();
                    // A file chosen by hand is no longer the check of the last write.
                    self.recheck = None;
                    self.sapp_recovery = Some(source);
                } else {
                    self.select_stock_source(Some(&source.path));
                }
                (true, text)
            }
            Err(reason) => {
                self.ask_for_original(&source.path, reason);
                (false, t(reason).into())
            }
        });
    }

    /// Mods that the app cannot take out: the user has to provide Nikon's original.
    pub fn ask_for_original(&mut self, path: &Path, reason: &'static str) {
        if [NOT_REBUILT, DAMAGED, MODEL_LOST].contains(&reason) {
            self.unusable_eg = Some((path.into(), reason));
        }
    }

    /// A file that must hold Nikon's original, or mods that the app can take out.
    pub fn pick_original(&mut self, path: &Path) {
        self.unusable_eg = None;
        self.accept_eg(EgSource::stock(path.into()));
    }

    /// The name of the backup folder and the time of the file are compared with the start of
    /// the write. Outside a backup folder only the time of the file speaks.
    pub fn backup_age(&self, path: &Path) -> BackupAge {
        let since = self.settings_open.as_ref().or(self.older_note.as_ref());
        let Some(since) = since else {
            return BackupAge::Before;
        };
        let Some((stamp, secs)) = split_time(since) else {
            return BackupAge::Unclear;
        };
        let time = std::fs::metadata(path).and_then(|m| m.modified()).ok();
        let filed = time.map(|time| match secs {
            Some(secs) => seconds(time) > secs,
            None => crate::platform::local_stamp(time).as_str() > stamp,
        });
        let Some(made) = session_stamp(path) else {
            return if filed == Some(false) { BackupAge::Before } else { BackupAge::Unclear };
        };
        match (made > stamp, filed) {
            (false, Some(false)) => BackupAge::Before,
            // An older note does not say that settings were written.
            (true, Some(true)) if self.settings_open.is_some() => BackupAge::After,
            _ => BackupAge::Unclear,
        }
    }

    pub fn pick_snor(&mut self, path: &Path) {
        self.snor_unclear = None;
        let age = self.backup_age(path);
        let read = if age == BackupAge::After {
            Err(HALF_SETTINGS)
        } else {
            SnorSource::read(path)
        };
        match read {
            Ok(source) if age == BackupAge::Unclear => {
                self.invalidate_review();
                self.sapp_snor = None;
                self.snor_unclear = Some((source, false));
                self.snor_pick = Some((false, t(UNCLEAR_SETTINGS).into()));
            }
            Ok(source) => self.choose_snor(source),
            // As with a firmware file, the earlier choice stays, so name the refused one.
            Err(reason) => {
                self.snor_pick = Some((false, format!("{}: {}", portable_path(path), t(reason))));
            }
        }
    }

    /// The yes for the one file of unclear date that is shown.
    pub fn confirm_unclear_snor(&mut self) {
        if let Some((source, _)) = self.snor_unclear.take_if(|(_, sure)| *sure) {
            self.choose_snor(source);
        }
    }

    fn choose_snor(&mut self, source: SnorSource) {
        self.invalidate_review();
        self.sapp_snor = Some(source);
        self.snor_pick = Some((true, t("SNOR file checked: size, content, and the saved SHA-256 if there is one.").into()));
    }

    pub fn open_stage_review(&mut self, path: PathBuf) {
        self.sapp_card = Some((path.clone(), inspect_boot_card(&path)));
        self.open_review(Review::Stage(path));
    }

    /// Start with the first confirmation. A finished check stays valid.
    pub fn open_review(&mut self, action: Review) {
        self.sapp_confirmed = false;
        self.sapp_final = false;
        self.image_works = (false, false);
        self.sapp_review = Some(action);
    }

    pub fn close_review(&mut self) {
        self.sapp_review = None;
        self.sapp_confirmed = false;
        self.sapp_final = false;
        self.image_works = (false, false);
    }

    /// Recovery can write any firmware that is complete. Only the user knows whether it worked.
    pub fn asks_if_image_works(&self) -> bool {
        self.sapp_recovery_mode
            && !self.image_works.1
            && matches!(self.sapp_review, Some(Review::Write))
    }

    /// Inspect a card once when it is selected or after the drives changed.
    pub fn check_selected_card(&mut self) {
        let path = self.selected_sd_volume().map(|v| v.path.clone());
        if self.sapp_card.as_ref().map(|(p, _)| p) != path.as_ref() {
            self.sapp_card = path.map(|p| {
                let card = inspect_boot_card(&p);
                (p, card)
            });
        }
    }

    /// Tools menu: the regular format warnings follow after the card is chosen.
    pub fn open_gpt(&mut self) {
        if self.is_sapp_running() || self.running_build().is_some() || self.card_format.is_some() {
            return;
        }
        self.invalidate_review();
        self.mod_stage_sd_target.clear();
        self.refresh_sd_volumes();
        self.gpt_open = true;
    }

    fn start_card_format(&mut self, ctx: &egui::Context, path: &Path, format: CardFormat) {
        let Some(volume) = self
            .selected_sd_volume()
            .filter(|v| v.path == path && v.still_mounted())
            .cloned()
        else {
            self.status_hint = Some((
                false,
                t("Drive changed or unavailable. Refresh drives and select it again.").into(),
            ));
            return;
        };
        if !crate::platform::can_format(volume.drive_type) {
            crate::platform::open_format_tool(&volume.path, format);
            self.gpt_open = false;
            return;
        }
        #[cfg(target_os = "macos")]
        {
            let (tx, rx) = mpsc::channel();
            let ctx = ctx.clone();
            self.card_format = Some((format, rx));
            thread::spawn(move || {
                let _awake = crate::platform::AwakeGuard::acquire();
                let _ = tx.send(zf_repacker_core::sd::format_sd_card(&volume, format));
                ctx.request_repaint();
            });
        }
        #[cfg(not(target_os = "macos"))]
        let _ = ctx;
    }

    fn poll_card_format(&mut self) {
        let Some((format, result)) = self.card_format.as_ref().and_then(|(f, rx)| match rx.try_recv() {
            Ok(result) => Some((*f, result)),
            Err(mpsc::TryRecvError::Empty) => None,
            Err(mpsc::TryRecvError::Disconnected) => Some((*f, Err(String::new()))),
        }) else {
            return;
        };
        self.card_format = None;
        self.gpt_open = false;
        self.refresh_sd_volumes();
        // The card is a new drive now, so it needs a new confirmation.
        self.mod_stage_sd_target.clear();
        self.status_hint = Some(match result {
            Ok(()) => (
                true,
                t(match format {
                    CardFormat::Sapp => "The card is formatted as FAT32. Choose it again, then copy SAPPLED.BIN to it.",
                    CardFormat::Gpt => "The card is formatted with GPT and exFAT. SAPP does not work from it.",
                })
                .into(),
            ),
            Err(reason) => (false, format_failed(format, &reason)),
        });
    }

    #[cfg(target_os = "macos")]
    pub fn eject_card(&mut self) {
        let Some(path) = self.selected_sd_volume().map(|v| v.path.clone()) else {
            return;
        };
        let ok = std::process::Command::new("/usr/sbin/diskutil")
            .arg("eject")
            .arg(&path)
            .output()
            .is_ok_and(|o| o.status.success());
        self.refresh_sd_volumes();
        self.status_hint = Some((
            ok,
            t(if ok {
                "The card is ejected. You can take it out."
            } else {
                "The card is in use. Close other windows and eject it in Finder."
            })
            .into(),
        ));
    }

    pub fn set_recovery_mode(&mut self, recover: bool) {
        self.invalidate_review();
        if matches!(self.usb_step, UsbStep::Backup | UsbStep::Verify | UsbStep::Write) {
            self.usb_step = match (self.probed(), recover) {
                (false, _) => UsbStep::Connect,
                (true, true) => UsbStep::Write,
                (true, false) => UsbStep::Backup,
            };
        }
        self.sapp_recovery_mode = recover;
        self.snor_mode = false;
        self.sapp_recovery = None;
        self.recheck = None;
        self.sapp_pick = None;
        self.sapp_snor = None;
        self.snor_pick = None;
        self.snor_unclear = None;
        if self.write_finished() || self.write_failed() {
            self.sapp_job = None;
            self.usb_step = UsbStep::Connect;
        }
    }

    /// Open the recovery page. `snor` also restores settings and calibration.
    pub fn enter_recovery(&mut self, snor: bool) {
        if self.is_sapp_running() || self.running_build().is_some() {
            return;
        }
        self.set_tab(ActiveTab::SappFlash);
        if self.boot_alarm {
            return;
        }
        self.set_recovery_mode(true);
        self.snor_mode = snor;
        if self.usb_step == UsbStep::Card && self.probed() {
            self.usb_step = UsbStep::Write;
        }
    }

    /// The normal way to recovery. Half-written settings need the advanced one, which asks first.
    /// While the bootloader alarm is set, the page shows nothing else.
    pub fn resume_recovery(&mut self) {
        if self.settings_open.is_some() && !self.boot_alarm {
            self.snor_caution = Some(false);
        } else {
            self.unfinished_write = false;
            self.enter_recovery(false);
        }
    }

    /// Compare the camera again with the file that was just written.
    pub fn start_recheck(&mut self) {
        let Some(recheck) = self.recheck.take() else {
            return;
        };
        self.enter_recovery(false);
        self.usb_step = UsbStep::Connect;
        self.sapp_pick = Some((
            true,
            t("This is the version that was just written. Check it, nothing is written now.").into(),
        ));
        self.recovery_record = None;
        self.sapp_recovery = Some(recheck.source.clone());
        self.recheck = Some(recheck);
    }

    pub fn set_backup_folder(&mut self, folder: &Path) {
        let unlisted = self.drives_unanswered;
        if let Some(reason) = crate::platform::folder_problem(folder, &self.detected_volumes, unlisted) {
            self.status_hint = Some((false, t(reason).into()));
            return;
        }
        let changed = expand_tilde_path(&self.sapp_backup_dir) != folder
            || self
                .sapp_backup
                .as_ref()
                .is_some_and(|b| b.dir.parent().and_then(|p| p.canonicalize().ok()) != folder.canonicalize().ok());
        let (open, old) = (self.open_write(), self.write_marker());
        let before = std::mem::replace(&mut self.sapp_backup_dir, portable_path(folder));
        if changed {
            let new = self.write_marker();
            // The new folder may hold the note of another write. It is asked about as at a start.
            let there = if new.is_file() && new.canonicalize().ok() != old.canonicalize().ok() {
                self.open_write()
            } else {
                None
            };
            self.unfinished_write |= there.is_some();
            // The note is about the camera, so it moves along.
            if let Some(mut note) = open {
                if let Some(there) = there {
                    note = note.and(there);
                }
                if let Err(error) = self.note_open_write(&note) {
                    self.status_hint = Some((false, format!("{} · {error}", portable_path(&self.write_marker()))));
                    self.sapp_backup_dir = before;
                    return;
                }
                if old.canonicalize().ok() != new.canonicalize().ok() {
                    self.delete_note(old);
                }
            }
            let open = self.open_write();
            self.show_note(open.as_ref());
            self.sapp_backup = None;
            self.sapp_verified = false;
        }
        crate::platform::set_folder(folder);
        self.refresh_sapp_backup_status();
        self.mark_prefs_changed();
    }

    /// Example states for `--check-window` and the layout tests. No device is used.
    pub fn preview_usb(&mut self, state: &str) {
        use zf_repacker_core::sd::DriveKind;
        // The same screen while settings are still open.
        self.settings_open = state.ends_with("-settings").then(|| "20261222-150000".into());
        self.older_note = state.ends_with("-older").then(|| "20261222-150000".into());
        self.write_open = ["-settings", "-older", "-open"].iter().any(|end| state.ends_with(end));
        self.boot_alarm = state == "boot" || state.ends_with("-boot");
        self.outside_differs = state.ends_with("-outside");
        let state = ["-settings", "-older", "-open", "-boot", "-outside"].iter().fold(state, |s, end| s.trim_end_matches(end));
        let home = expand_tilde_path("~/Documents/ZfSappBackups");
        let session = home.join("zf-nor-backup-20261222-150000");
        // Later screens check that the drive is still there. The question only shows its path.
        let mount = if state == "drive" {
            PathBuf::from(if cfg!(windows) { "E:\\" } else { "/Volumes/NIKON Z F" })
        } else {
            std::env::current_dir().unwrap_or_default()
        };
        if !matches!(state, "usb" | "card" | "ready" | "format" | "format-last" | "gpt" | "gpt-format" | "gpt-last" | "copy" | "copy-last"
            | "connect" | "connected" | "working" | "backup" | "verify" | "backed-up" | "sha" | "original" | "unknown" | "lost" | "write" | "checked" | "same" | "erased"
            | "review" | "last" | "finished" | "failed" | "unchecked" | "differs" | "outside" | "boot" | "recovery" | "snor" | "snor-unclear" | "snor-last" | "works" | "snor-works" | "drive"
            | "caution" | "agree" | "folder" | "sd-backup" | "recovery-start" | "snor-start" | "reading" | "writing" | "close" | "close-last" | "unfinished")
        {
            return;
        }
        self.sapp_backup_dir = "~/Documents/ZfSappBackups".into();
        self.sapp_bundle_error = None;
        self.sapp_bundle.get_or_insert_with(|| SappBundlePaths {
            python_bin: "python3".into(),
            script_path: "unused".into(),
            sappled_path: "unused".into(),
            repacker_cli_path: "unused".into(),
            // Windows shows no step without this file, so name one that exists.
            sapp_cli_path: std::env::current_exe().unwrap_or_default(),
            work_dir: ".".into(),
        });
        match state {
            "agree" => self.agreed = false,
            "folder" => self.folder_chosen = false,
            "sd-backup" => self.open_sd_build(),
            "caution" => self.snor_caution = Some(false),
            "unfinished" => self.unfinished_write = true,
            "recovery-start" | "snor-start" => self.enter_recovery(state == "snor-start"),
            "close" | "close-last" => self.close_ask = Some(state == "close-last"),
            _ => {}
        }
        if matches!(state, "usb" | "agree" | "folder" | "sd-backup" | "caution" | "unfinished" | "recovery-start" | "snor-start") {
            return;
        }
        self.mod_stage_sd_target = mount.display().to_string();
        self.detected_volumes = vec![DetectedVolume {
            name: "NIKON Z F".into(),
            drive_name: "SD Card Reader".into(),
            capacity_bytes: 64_000_000_000,
            capacity_display: "64 GB".into(),
            drive_type: DriveKind::SdCard,
            protocol: "Secure Digital".into(),
            path: mount.clone(),
            is_nikon_hint: true,
            mount_id: None,
        }];
        if state == "drive" {
            self.mod_stage_sd_target.clear();
            self.ask_drive(&mount);
            return;
        }
        let fresh = !matches!(state, "card" | "format" | "format-last" | "gpt" | "gpt-format" | "gpt-last");
        self.sapp_card = Some((
            mount.clone(),
            BootCard {
                has_photos: !fresh,
                ..Default::default()
            },
        ));
        match state {
            "format" | "format-last" => self.open_review(Review::Format(mount, CardFormat::Sapp)),
            "gpt" => self.gpt_open = true,
            "gpt-format" | "gpt-last" => {
                self.gpt_open = true;
                self.open_review(Review::Format(mount, CardFormat::Gpt));
            }
            "copy" | "copy-last" => self.open_review(Review::Stage(mount)),
            _ => {}
        }
        if matches!(state, "card" | "ready" | "format" | "format-last" | "gpt" | "gpt-format" | "gpt-last" | "copy" | "copy-last") {
            self.sapp_confirmed = state.ends_with("-last");
            self.sapp_final = self.sapp_confirmed;
            return;
        }
        self.usb_step = UsbStep::Connect;
        if state == "connect" {
            return;
        }
        self.sapp_tty_override = "/dev/cu.usbmodem1401".into();
        if state == "connected" {
            return;
        }
        self.sapp_probed_tty = Some(self.sapp_tty_override.clone());
        self.usb_step = UsbStep::Backup;
        if state == "working" {
            return;
        }
        self.camera_works = true;
        if state == "backup" {
            return;
        }
        self.sapp_backup = Some(BackupInfo {
            dir: session.clone(),
            version: Some("03.01.00".into()),
            stock: true,
        });
        self.usb_step = UsbStep::Verify;
        if state == "verify" {
            return;
        }
        self.sapp_verified = true;
        if state == "backed-up" {
            return;
        }
        self.usb_step = UsbStep::Write;
        // This file exists on every system, so that the page shows a found source.
        let example = home.join("zf-nor-backup-20261220-101500/nor-full-128m.bin");
        let source = if example.is_file() {
            example
        } else {
            std::env::current_exe().unwrap_or_default()
        };
        self.sapp_stock_eg_path = portable_path(&source);
        self.sapp_pick = Some((
            true,
            t("Unmodified: the SHA-256 is exactly that of Nikon's original C 3.01.").into(),
        ));
        if matches!(state, "recovery" | "erased" | "same" | "snor" | "snor-unclear" | "snor-last" | "works" | "snor-works") {
            self.sapp_backup = None;
            self.sapp_verified = false;
            self.sapp_recovery_mode = true;
            self.sapp_recovery = Some(EgSource::stock(source.clone()));
        }
        if state == "recovery" {
            self.recovery_modded = true;
            self.recovery_record = Some(source.clone());
            self.sapp_pick = Some((
                true,
                fill(
                    "Modded firmware: exactly the release zf-mods {} (EG {}). Nikon's original C 3.01 was rebuilt from it, and its SHA-256 is correct.",
                    &[&"v0.5.8-beta3", &"03.01.02"],
                ),
            ));
        }
        if state == "erased" {
            self.recovery_modded = true;
            self.recovery_erased = true;
            self.recovery_record = Some(source.clone());
            self.sapp_pick = Some((
                true,
                t("Nikon's original C 3.01 was rebuilt from this file, and its SHA-256 is correct.").into(),
            ));
        }
        if state == "lost" {
            self.ask_for_original(&source, MODEL_LOST);
            return;
        }
        if state == "unknown" {
            self.sapp_pick = Some((
                true,
                fill(
                    "Modded firmware with other mods (EG {}), checksum correct. Nikon's original C 3.01 was rebuilt from it, and its SHA-256 is correct.",
                    &[&"03.01.00"],
                ),
            ));
        }
        if matches!(state, "snor" | "snor-last" | "snor-works") {
            self.snor_mode = true;
            self.sapp_snor = Some(SnorSource {
                path: source.clone(),
                sha256: "0".repeat(64),
            });
            self.snor_pick = Some((
                true,
                t("SNOR file checked: size, content, and the saved SHA-256 if there is one.").into(),
            ));
        }
        if state == "snor-unclear" {
            self.snor_mode = true;
            self.snor_unclear = Some((SnorSource { path: source, sha256: "0".repeat(64) }, false));
            self.snor_pick = Some((false, t(UNCLEAR_SETTINGS).into()));
            return;
        }
        if state == "original" {
            self.unusable_eg = Some((source, NOT_REBUILT));
            return;
        }
        if state == "sha" {
            self.sha_check = Some(ShaCheck {
                path: source.clone(),
                result: Some(Ok(STOCK_EG_SHA256.into())),
                expected: STOCK_EG_SHA256.into(),
            });
            return;
        }
        if matches!(state, "reading" | "writing" | "close" | "close-last") {
            let (tx, rx) = mpsc::channel();
            let mut lines: Vec<String> = Vec::new();
            if state == "reading" {
                self.sapp_backup = None;
                self.sapp_verified = false;
                self.usb_step = UsbStep::Backup;
                lines.push("[BACKUP SAP1] Pulling full 128 MiB NOR + SNOR_USER -> nor-full-128m.bin".into());
                lines.extend((1..=4).map(|n| format!("[BACKUP 128MiB] chunk {n}/8")));
                lines.push("[PROGRESS phase=backup done=72351744 total=134217728 detail=bytes]".into());
            } else {
                lines.push("[VALIDATE ROUND 1 PASS] The camera still matches the backup".into());
                lines.push("[WRITE SAP1] Diff flashing 339 changed 64 KiB NOR units via `sapp nor-push`. Equal units are not touched.".into());
                lines.extend((1..=120u32).map(|n| {
                    let (unit, crc) = (n + 21, n.wrapping_mul(0x9e37_79b9));
                    format!(
                        "  [{n:3}/339] unit {unit:4} (0x{:08x}) {crc:08x} -> {:08x} [HW VERIFIED]",
                        unit * 65536,
                        crc.rotate_left(13)
                    )
                }));
                lines.push("[PROGRESS phase=write done=362 total=1017 detail=block_steps]".into());
            }
            for line in lines {
                let _ = tx.send(crate::sapp_runner::SappJobEvent::Line(line));
            }
            // The example must look busy, so its sender stays open.
            std::mem::forget(tx);
            self.sapp_job = Some(SappBackgroundJob::new(
                if state == "reading" {
                    SappJobKind::BackupOnly
                } else {
                    SappJobKind::ApplyFlash
                },
                rx,
            ));
            return;
        }
        if matches!(state, "write" | "recovery" | "erased" | "snor") {
            return;
        }
        let (_, rx) = mpsc::channel();
        let kind = if matches!(state, "finished" | "failed" | "unchecked" | "differs" | "outside" | "boot") {
            SappJobKind::ApplyFlash
        } else {
            SappJobKind::PreflightFlash
        };
        let mut job = SappBackgroundJob::new(kind, rx);
        job.running = false;
        job.last_success = Some(!matches!(state, "failed" | "unchecked" | "differs" | "outside" | "boot"));
        job.round1_passed = true;
        job.round2_passed = state == "finished";
        if state == "boot" {
            job.error = crate::views::sapp_flash::BOOT_CHANGED.into();
        }
        if state == "failed" {
            job.error = "USB connection lost".into();
        }
        let recheck = Some(Recheck { source: EgSource::stock(source.clone()), rest: String::new() });
        if state == "differs" {
            let settings = self.settings_open.is_some();
            job.error = if settings { views::sapp_flash::BAD_SETTINGS } else { views::sapp_flash::DIFFERENCE }.into();
            self.recheck = recheck.clone().filter(|_| !settings);
        }
        if state == "outside" {
            job.error = views::sapp_flash::OTHER_AREA.into();
            if self.settings_open.is_some() {
                job.error.insert_str(0, views::sapp_flash::BAD_SETTINGS);
            }
        }
        if state == "unchecked" {
            job.error = format!("USB connection lost\n{}", crate::sapp_runner::ALL_WRITTEN);
            self.recheck = recheck;
        }
        job.checked = Some(CheckedWrite {
            build_check: Some((2_561, 642)),
            unknown_models: if state == "unknown" { vec!["Bird (PCNNP 744)".into()] } else { vec![] },
            target: EgSource {
                path: source,
                expected: Some("c80bed94f9b7b9283edd9144789825974df49f73c7592211aa2ccd2a8d11ceb2".into()),
                capture: None,
            },
            units: if state == "same" { 0 } else { 339 },
            snor_units: self.snor_mode.then_some(12),
            version: "03.01.00".into(),
            trailer: crate::sapp_guard::Trailer::Valid,
        });
        self.sapp_preflight = self.flash_plan();
        self.sapp_job = Some(job);
        if matches!(state, "review" | "last" | "snor-last" | "works" | "snor-works") {
            self.open_review(Review::Write);
            self.sapp_confirmed = state != "review";
            self.sapp_final = state != "review";
            self.image_works = (true, !state.ends_with("works"));
        }
    }

    pub fn write_finished(&self) -> bool {
        // Also after Check again: the helper then compares the whole flash.
        self.sapp_job.as_ref().is_some_and(|j| j.last_success == Some(true) && j.round2_passed)
    }

    /// A write started and its result is not confirmed.
    pub fn write_failed(&self) -> bool {
        self.sapp_job.as_ref().is_some_and(|j| {
            j.kind.is_full_flash()
                && (j.unconfirmed() || j.last_success == Some(false))
                && !j.nothing_written()
                // A check after a write can find a difference too.
                || j.final_difference()
        })
    }

    /// The helper of an app that was closed during a write may add the alarm to the note at any time.
    fn look_for_boot_alarm(&mut self) {
        self.last_note_look = std::time::Instant::now();
        if self.boot_alarm || self.is_sapp_running() {
            return;
        }
        if let Some(note) = self.open_write().filter(|note| note.boot) {
            self.show_note(Some(&note));
        }
    }

    /// The only way out of the bootloader alarm. The write itself is still open, so the app asks about it.
    pub fn clear_boot_alarm(&mut self) {
        let mut note = self.open_write().unwrap_or(Note { settings: None, older: None, boot: true });
        note.boot = false;
        if let Err(error) = self.note_open_write(&note) {
            self.status_hint = Some((false, format!("{} · {error}", portable_path(&self.write_marker()))));
            return;
        }
        self.boot_sure = false;
        self.set_recovery_mode(false);
        self.unfinished_write = true;
    }

    /// The smaller steps inside the current entry of the top bar.
    pub fn sub_steps(&self) -> &'static [UsbStep] {
        match self.usb_step {
            UsbStep::Card | UsbStep::Connect => &[UsbStep::Card, UsbStep::Connect],
            UsbStep::Backup | UsbStep::Verify => &[UsbStep::Backup, UsbStep::Verify],
            UsbStep::Write => &[],
        }
    }

    /// Step 3 offers the SD card way as well. It needs no backup, but one is recommended.
    pub fn open_sd_build(&mut self) {
        self.set_tab(ActiveTab::BuildEg);
        self.sd_backup_ask = !self.sd_backup_asked && self.sapp_backup.is_none();
        self.sd_backup_asked = true;
    }

    /// The top bar. Flash only exists once a backup was compared with the camera.
    /// From the question of the SD card way to step 4, or to what must be done before it.
    pub fn go_to_backup(&mut self) {
        self.sd_backup_ask = false;
        self.set_tab(ActiveTab::SappFlash);
        if self.probed() {
            self.usb_step = UsbStep::Backup;
        } else {
            self.usb_step = if self.step_done(UsbStep::Card) { UsbStep::Connect } else { UsbStep::Card };
            self.status_hint = Some((true, t("Step 4 opens when the camera is connected. Prepare the card and start SAPP first.").into()));
        }
    }

    pub fn top_steps(&self) -> Vec<TopStep> {
        let usb = self.tab == ActiveTab::SappFlash;
        let sd_route = self.last_install_tab == ActiveTab::BuildEg;
        let on = |steps: &[UsbStep]| usb && steps.contains(&self.usb_step);
        let prepare = TopStep {
            label: "Prepare",
            go: Go::Usb(if self.step_done(UsbStep::Card) {
                UsbStep::Connect
            } else {
                UsbStep::Card
            }),
            active: on(&[UsbStep::Card, UsbStep::Connect]),
            done: self.probed(),
            open: true,
        };
        if self.sapp_recovery_mode {
            return vec![
                prepare,
                TopStep {
                    label: "Recovery",
                    go: Go::Usb(UsbStep::Write),
                    active: on(&[UsbStep::Write]),
                    done: self.write_finished(),
                    open: self.step_open(UsbStep::Write),
                },
            ];
        }
        let install = matches!(self.tab, ActiveTab::SappFlash | ActiveTab::BuildEg);
        let tab = |label, tab, done| TopStep {
            label,
            go: Go::Tab(tab),
            active: self.tab == tab,
            done,
            open: true,
        };
        let mut steps = vec![
            tab("Select Mods", ActiveTab::ModStudio, self.tab != ActiveTab::ModStudio),
            tab("AF Models", ActiveTab::AfModels, install),
        ];
        if sd_route {
            steps.push(tab("Build FW", ActiveTab::BuildEg, false));
            return steps;
        }
        steps.push(prepare);
        steps.push(TopStep {
            label: "Back up",
            go: Go::Usb(if self.sapp_backup.is_some() {
                UsbStep::Verify
            } else {
                UsbStep::Backup
            }),
            active: on(&[UsbStep::Backup, UsbStep::Verify]),
            done: self.sapp_verified || self.write_finished(),
            open: self.step_open(UsbStep::Backup),
        });
        if self.write_unlocked() || usb && self.usb_step == UsbStep::Write {
            steps.push(TopStep {
                label: "Build / Flash",
                go: Go::Usb(UsbStep::Write),
                active: on(&[UsbStep::Write]),
                done: self.write_finished(),
                open: self.step_open(UsbStep::Write),
            });
        }
        steps
    }

    pub fn go(&mut self, target: Go) {
        match target {
            Go::Tab(tab) => self.set_tab(tab),
            Go::Usb(step) => {
                self.set_tab(ActiveTab::SappFlash);
                if !self.is_sapp_running() {
                    self.usb_step = step;
                }
            }
        }
    }

    pub fn step_done(&self, step: UsbStep) -> bool {
        match step {
            UsbStep::Card => self.usb_step != UsbStep::Card || self.probed(),
            UsbStep::Connect => self.probed(),
            UsbStep::Backup => self.sapp_backup.is_some(),
            UsbStep::Verify => self.sapp_verified,
            UsbStep::Write => self.write_finished(),
        }
    }

    pub fn step_open(&self, step: UsbStep) -> bool {
        self.usb_step == step
            || match step {
                UsbStep::Card | UsbStep::Connect => true,
                UsbStep::Backup => self.probed(),
                UsbStep::Verify => self.probed() && self.sapp_backup.is_some(),
                UsbStep::Write => self.probed() && self.write_unlocked(),
            }
    }

    /// Mods need a backup that was compared with the camera. A recovery needs
    /// neither, because the camera may no longer hold anything worth saving.
    pub fn write_unlocked(&self) -> bool {
        self.sapp_recovery_mode || self.sapp_verified && self.sapp_backup.is_some()
    }

    pub fn start_sapp_verify(&mut self, ctx: &egui::Context) {
        let Some(dir) = self.sapp_backup.as_ref().map(|b| b.dir.clone()) else {
            return;
        };
        self.sapp_verified = false;
        self.spawn_sapp_cmd(
            ctx,
            SappJobKind::VerifyBackup,
            vec![
                "verify-backup".into(),
                "--backup-session".into(),
                dir.display().to_string(),
            ],
            None,
        );
    }

    pub fn stock_source(&self) -> Option<EgSource> {
        if !self.sapp_stock_eg_path.is_empty() {
            return Some(EgSource::stock(expand_tilde_path(&self.sapp_stock_eg_path)));
        }
        // A fresh camera backup during preflight must not replace the reviewed source.
        self.sapp_preflight
            .as_ref()
            .filter(|p| p.build.is_some())
            .map(|p| &p.source)
            .or_else(|| stock_image(&self.sapp_images))
            .cloned()
            .or_else(|| {
                // No original on this computer: the backup just made can take its place.
                let backup = self.sapp_backup.as_ref().filter(|b| b.takes_mods())?;
                Some(EgSource::stock(backup.dir.join("eg-live-before.bin")))
            })
    }

    /// AF models in the starting file that are not from zf-mods, from the last check or the chosen file.
    pub fn unknown_models(&self) -> &[String] {
        match self.checked_write() {
            Some(checked) => &checked.unknown_models,
            None => &self.unknown_models,
        }
    }

    pub fn choose_unknown_models(&mut self, keep: bool) {
        // The names come from the last check, which a new choice makes invalid.
        self.unknown_models = self.unknown_models().to_vec();
        self.keep_unknown_models = keep;
        self.invalidate_review();
    }

    /// The starting file is the backup of a camera that already has mods.
    pub fn starts_from_modded_backup(&self) -> bool {
        self.sapp_backup.as_ref().is_some_and(|b| {
            !b.stock && self.stock_source().is_some_and(|s| s.path.starts_with(&b.dir))
        })
    }

    pub fn flash_plan(&self) -> Option<FlashPlan> {
        if !self.probed()
            || !self.backup_folder_valid()
            || self.sapp_bundle.is_none()
            || self.running_build().is_some()
            || self.is_sapp_running()
            || self.tab != ActiveTab::SappFlash
        {
            return None;
        }
        let snor = if self.snor_mode {
            Some(self.sapp_snor.clone().filter(|s| s.path.is_file())?)
        } else {
            None
        };
        let (source, build) = if self.sapp_recovery_mode {
            let source = self.sapp_recovery.clone()?;
            let original =
                source.capture.is_none() && source.expected.as_deref() == Some(STOCK_EG_SHA256);
            if !original && self.recovery_record.is_none() && !self.rechecking() {
                return None;
            }
            (source, None)
        } else {
            if self.lib_load_error.is_some() {
                return None;
            }
            (
                self.stock_source()?,
                Some((
                    self.sapp_eg_version.clone(),
                    self.sapp_selected_banks_csv(),
                    self.sapp_af_csv(),
                    self.active_wifi_region(),
                )),
            )
        };
        if !source.path.is_file() {
            return None;
        }
        Some(FlashPlan {
            tty: self.selected_tty()?.into(),
            folder: expand_tilde_path(&self.sapp_backup_dir),
            backup: if self.sapp_recovery_mode {
                None
            } else if self.sapp_verified {
                let backup = self.sapp_backup.as_ref().filter(|b| b.takes_mods())?;
                Some(backup.dir.clone())
            } else {
                return None;
            },
            source,
            snor,
            keep_unknown_models: self.keep_unknown_models && build.is_some(),
            record: self.recovery_record.clone().filter(|_| build.is_none()),
            build,
        })
    }

    /// The chosen file is the version that was just written. It may be compared, but never
    /// written from here, because recovery installs no mods.
    pub fn rechecking(&self) -> bool {
        self.sapp_recovery_mode
            && self.recovery_record.is_none()
            && self.recheck.as_ref().is_some_and(|r| self.sapp_recovery.as_ref() == Some(&r.source))
    }

    pub fn checked_write(&self) -> Option<&CheckedWrite> {
        let plan = self.sapp_preflight.as_ref()?;
        let job = self.sapp_job.as_ref()?;
        if job.kind != SappJobKind::PreflightFlash
            || job.last_success != Some(true)
            || !(job.round1_passed || plan.backup.is_none())
            || &self.flash_plan()? != plan
        {
            return None;
        }
        job.checked.as_ref().filter(|w| w.target.path.is_file())
    }

    fn sapp_selected_banks_csv(&self) -> String {
        if self.selected_optional_banks.is_empty() {
            "minimum".to_string()
        } else {
            self.selected_optional_banks
                .iter()
                .cloned()
                .collect::<Vec<_>>()
                .join(",")
        }
    }

    fn sapp_af_csv(&self) -> String {
        self.af_selection
            .slots
            .iter()
            .map(|(k, v)| format!("{k}={v}"))
            .collect::<Vec<_>>()
            .join(",")
    }

    fn spawn_sapp_cmd(
        &mut self,
        ctx: &egui::Context,
        kind: SappJobKind,
        mut args: Vec<String>,
        plan: Option<FlashPlan>,
    ) {
        self.look_for_boot_alarm();
        if self.is_sapp_running() || self.running_build().is_some() || self.boot_alarm {
            return;
        }
        let Some(bundle) = self.sapp_bundle.clone() else {
            return;
        };
        if kind != SappJobKind::StageSappLed {
            let Some(tty) = self.selected_tty() else {
                return;
            };
            if kind != SappJobKind::Probe && (!self.probed() || !self.backup_folder_valid()) {
                return;
            }
            args.extend([
                "--tty".into(),
                tty.into(),
                "--sapp".into(),
                bundle.sapp_cli_path.display().to_string(),
            ]);
        }
        if kind.is_full_flash() {
            self.earlier_write = self.open_write();
            let settings = plan.as_ref().is_some_and(|p| p.snor.is_some());
            let mut note = Note {
                settings: settings.then(|| started(std::time::SystemTime::now())),
                older: None,
                boot: false,
            };
            if let Some(earlier) = self.earlier_write.clone() {
                note = earlier.and(note);
            }
            // Without this note a force quit during a write could not be explained later.
            if let Err(error) = self.note_open_write(&note) {
                self.status_hint = Some((false, format!("{} · {error}", portable_path(&self.write_marker()))));
                return;
            }
        }
        args.insert(0, bundle.script_path.display().to_string());
        self.sapp_job = Some(SappBackgroundJob::spawn(
            ctx.clone(),
            kind,
            bundle.python_bin.clone(),
            args,
            bundle.work_dir.clone(),
            plan.clone(),
        ));
        self.invalidate_review();
        if kind == SappJobKind::PreflightFlash {
            self.sapp_preflight = plan;
        } else if kind.is_full_flash() {
            self.sapp_writing = plan;
        }
        self.mark_prefs_changed();
    }

    pub fn start_sapp_probe(&mut self, ctx: &egui::Context) {
        self.reset_probe();
        self.spawn_sapp_cmd(ctx, SappJobKind::Probe, vec!["probe".into()], None);
    }

    pub fn start_sapp_backup(&mut self, ctx: &egui::Context) {
        if !self.camera_works || self.sapp_recovery_mode {
            return;
        }
        self.sapp_backup = None;
        self.sapp_verified = false;
        self.spawn_sapp_cmd(
            ctx,
            SappJobKind::BackupOnly,
            vec![
                "backup".into(),
                "--backup-dir".into(),
                expand_tilde_path(&self.sapp_backup_dir)
                    .display()
                    .to_string(),
            ],
            None,
        );
    }

    pub fn preflight(&mut self, ctx: &egui::Context) {
        if let Some(plan) = self.flash_plan() {
            self.run_flash(ctx, plan, SappJobKind::PreflightFlash);
        }
    }

    pub fn can_copy_helper(path: &Path) -> bool {
        match path.join("SAPPLED.BIN").symlink_metadata() {
            Ok(meta) => meta.is_file(),
            Err(e) => e.kind() == std::io::ErrorKind::NotFound,
        }
    }

    pub fn confirm_sapp_review(&mut self, ctx: &egui::Context) {
        // The GPT window opens from the Tools menu on every page.
        let from_tools = self.gpt_open && matches!(self.sapp_review, Some(Review::Format(..)));
        if (self.tab != ActiveTab::SappFlash && !from_tools)
            || !self.sapp_confirmed
            || !self.sapp_final
            || self.asks_if_image_works()
            || self.is_sapp_running()
            || self.running_build().is_some()
        {
            return;
        }
        let action = self.sapp_review.take();
        self.close_review();
        match action {
            Some(Review::Format(path, format)) => self.start_card_format(ctx, &path, format),
            Some(Review::Stage(path)) => {
                let Some(bundle) = &self.sapp_bundle else {
                    return;
                };
                if !self.can_stage()
                    || !self
                        .selected_sd_volume()
                        .is_some_and(|v| v.path == path && v.still_mounted())
                    || !Self::can_copy_helper(&path)
                    || !inspect_boot_card(&path).problems.is_empty()
                {
                    self.mod_stage_sd_target.clear();
                    self.status_hint = Some((false, t("Drive changed or unavailable. Refresh drives and select it again.").into()));
                    return;
                }
                let args = vec![
                    "stage-sappled".into(),
                    path.display().to_string(),
                    "--sappled".into(),
                    bundle.sappled_path.display().to_string(),
                ];
                self.reset_probe();
                self.spawn_sapp_cmd(ctx, SappJobKind::StageSappLed, args, None);
            }
            Some(Review::Write) => {
                self.recheck_usb_ports();
                let Some(checked) = self.checked_write() else {
                    self.status_hint =
                        Some((false, t("Settings changed. Run the check again.").into()));
                    return;
                };
                let target = checked.target.clone();
                if self.rechecking() {
                    return;
                }
                let Some(mut plan) = self.sapp_preflight.take() else {
                    return;
                };
                let kind = if plan.build.is_some() {
                    SappJobKind::ApplyFlash
                } else {
                    SappJobKind::RecoverEg
                };
                // Apply exactly the dry-run output, never rebuild from editable inputs.
                plan.build = None;
                plan.source = target;
                self.run_flash(ctx, plan, kind);
            }
            None => {}
        }
    }

    fn run_flash(&mut self, ctx: &egui::Context, plan: FlashPlan, kind: SappJobKind) {
        let Some(bundle) = &self.sapp_bundle else {
            return;
        };
        let mut args = vec![
            "flash-eg".into(),
            "--backup-dir".into(),
            plan.folder.display().to_string(),
        ];
        match &plan.backup {
            Some(dir) => args.extend(["--backup-session".into(), dir.display().to_string()]),
            None => args.push("--skip-backup".into()),
        }
        if let Some((version, banks, af, wifi)) = &plan.build {
            args.extend([
                "--repacker-cli".into(),
                bundle.repacker_cli_path.display().to_string(),
                "--banks".into(),
                banks.clone(),
                "--af".into(),
                af.clone(),
                "--version".into(),
                version.clone(),
            ]);
            if let Some(region) = wifi {
                args.extend(["--wifi-region".into(), region.clone()]);
            }
            if plan.keep_unknown_models {
                args.push("--keep-unknown-models".into());
            }
        }
        if let Some(record) = &plan.record {
            args.extend(["--camera-record".into(), record.display().to_string()]);
        }
        if let Some(recheck) = self.recheck.as_ref().filter(|_| self.rechecking()) {
            args.extend(["--expected-rest".into(), recheck.rest.clone()]);
        }
        if kind.is_full_flash() {
            args.push("--apply".into());
            // The tool reads the file again: it must still be the checked one.
            if let Some(hash) = &plan.source.expected {
                args.extend(["--expected-eg-sha256".into(), hash.clone()]);
            }
        }
        self.spawn_sapp_cmd(ctx, kind, args, Some(plan));
    }

    fn handle_dropped_files(&mut self, ctx: &egui::Context) {
        let dropped = ctx.input(|i| i.raw.dropped_files.clone());
        if dropped.is_empty() {
            return;
        }
        let paths: Vec<PathBuf> = dropped.into_iter().filter_map(|f| f.path).collect();
        if paths.is_empty() {
            return;
        }
        let tab = self.tab;
        let tx = self.probe_tx.clone();
        let repaint = ctx.clone();
        self.status_hint = Some((
            true,
            fill("Classifying {} dropped item(s)...", &[&paths.len()]),
        ));
        thread::spawn(move || {
            let items = paths.iter().map(|path| classify_input(path)).collect();
            let _ = tx.send(ProbeWorkerMsg::DroppedClassified { tab, items });
            repaint.request_repaint();
        });
    }

    fn apply_dropped_classifications(
        &mut self,
        ctx: &egui::Context,
        tab: ActiveTab,
        items: Vec<(PathClassification, Option<SiblingKeyHint>)>,
    ) {
        let mut notes = Vec::new();
        for (class, sibling) in items {
            let path = &class.path;
            let fname = path
                .file_name()
                .unwrap_or_default()
                .to_string_lossy()
                .into_owned();

            match tab {
                ActiveTab::SappFlash => {
                    if self.is_sapp_running() || self.sapp_review.is_some() {
                        continue;
                    }
                    match &class.kind {
                        DetectedFileKind::NonEmptyDirectory {
                            has_dcim,
                            has_zf_bin,
                        } if *has_dcim || *has_zf_bin => {
                            self.ask_drive(path);
                            notes.push(fill("SD Mount <- {}", &[&fname]));
                        }
                        DetectedFileKind::EmptyDirectory
                        | DetectedFileKind::NonEmptyDirectory { .. } => {
                            self.set_backup_folder(path);
                        }
                        DetectedFileKind::StockC301Package { .. } => {
                            self.accept_input(ctx, ProbeSlot::Stock, class, None);
                            notes.push(fill("Stock FW saved for SD build · {}", &[&fname]));
                        }
                        DetectedFileKind::CandidateEg { .. }
                        | DetectedFileKind::Unknown { is_dir: false, bytes: 134_217_728, .. } => {
                            if self.sapp_recovery_mode {
                                notes.push(fill("Recovery EG · {}", &[&fname]));
                            } else {
                                notes.push(fill("Stock source · {}", &[&fname]));
                            }
                            self.pick_eg(path);
                            if let Some((false, reason)) = &self.sapp_pick {
                                self.status_hint = Some((false, format!("{fname}: {reason}")));
                                return;
                            }
                        }
                        _ => {
                            notes.push(fill(
                                "Ignored {}: drop a 128 MiB NOR backup, stock EG, or backup folder",
                                &[&fname],
                            ));
                        }
                    }
                }
                ActiveTab::ModStudio | ActiveTab::AfModels | ActiveTab::BuildEg => {
                    match &class.kind {
                        DetectedFileKind::StockC301Package { .. } => {
                            self.accept_input(ctx, ProbeSlot::Stock, class, None);
                            notes.push(fill("Stock FW <- {}", &[&fname]));
                        }
                        DetectedFileKind::CandidateEg { .. } => {
                            if tab == ActiveTab::BuildEg {
                                self.eg.accept(class);
                                self.build_fw_custom_eg = true;
                                notes.push(fill("Custom .eg.bin <- {}", &[&fname]));
                            } else {
                                notes.push(fill("Ignored {}: drop custom .eg.bin on SD Card FW Build or stock EG on USB SAPP Flash", &[&fname]));
                            }
                        }
                        DetectedFileKind::ComposeStageDir { eg_path } => {
                            if tab == ActiveTab::BuildEg {
                                self.eg.path = eg_path.display().to_string();
                                self.build_fw_custom_eg = true;
                                self.trigger_classify_slot(ctx, ProbeSlot::Eg);
                                notes.push(fill("Custom .eg.bin from stage dir <- {}", &[&fname]));
                            } else {
                                notes.push(fill(
                                    "Ignored {}: drop the folder on SD Card FW Build",
                                    &[&fname],
                                ));
                            }
                        }
                        DetectedFileKind::KeyJson
                        | DetectedFileKind::XorBodyStream
                        | DetectedFileKind::DigestSuffixK8 => {
                            notes.push(format!("{} ← {fname}", class.display_kind()));
                            self.accept_picked_file(ctx, class, sibling);
                        }
                        DetectedFileKind::NonEmptyDirectory {
                            has_dcim,
                            has_zf_bin,
                        } if *has_dcim || *has_zf_bin => {
                            self.ask_drive(path);
                            notes.push(fill("SD Mount <- {}", &[&fname]));
                        }
                        _ => {
                            notes.push(fill("Ignored {}: {}", &[&fname, &class.display_kind()]));
                        }
                    }
                }
            }
        }

        self.mark_prefs_changed();
        if !notes.is_empty() {
            self.status_hint = Some((true, notes.join("  |  ")));
        }
    }

    pub fn set_tab(&mut self, tab: ActiveTab) {
        if tab != self.tab {
            self.invalidate_review();
        }
        // Recovery never leads to a page with mods.
        if tab != ActiveTab::SappFlash && self.sapp_recovery_mode && !self.is_sapp_running() {
            self.set_recovery_mode(false);
        }
        self.tab = tab;
        if matches!(tab, ActiveTab::SappFlash | ActiveTab::BuildEg) {
            self.last_install_tab = tab;
        }
    }

    /// This file exists from the start of a write until the camera was read back.
    fn write_marker(&self) -> PathBuf {
        expand_tilde_path(&self.sapp_backup_dir).join(WRITE_NOTE)
    }

    /// The unconfirmed write in the note.
    fn open_write(&mut self) -> Option<Note> {
        self.delete_stale_notes();
        let path = self.write_marker();
        if self.stale_notes.contains(&path) {
            return None;
        }
        match std::fs::read_to_string(&path) {
            Ok(text) => {
                // Trimmed, so a note with other line ends says the same.
                let has = |note: &str| text.lines().any(|line| line.trim() == note.trim());
                let value = |prefix: &str| {
                    text.lines().find_map(|line| line.trim().strip_prefix(prefix.trim_end())).map(str::trim)
                };
                let time = |prefix| value(prefix).map_or_else(|| written(&path), str::to_owned);
                let settings = (has(SETTINGS_NOTE) || value(SINCE_NOTE).is_some()).then(|| time(SINCE_NOTE));
                let older = (settings.is_none() && !has(FIRMWARE_NOTE)).then(|| time(OLDER_NOTE));
                Some(Note { settings, older, boot: has(BOOT_NOTE) || self.boot_alarm })
            }
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
                (self.settings_open.is_some() || self.boot_alarm)
                    .then(|| Note { settings: self.settings_open.clone(), older: None, boot: self.boot_alarm })
            }
            // Nobody knows what it says.
            Err(_) => Some(Note { settings: Some(UNKNOWN_TIME.into()), older: None, boot: self.boot_alarm }),
        }
    }

    fn note_open_write(&mut self, note: &Note) -> std::io::Result<()> {
        self.delete_stale_notes();
        let mut text = String::from("The app started to write to the camera. This file is removed after the camera was read back and compared.\n");
        match (&note.settings, &note.older) {
            (Some(since), _) => text += &format!("{SETTINGS_NOTE}{SINCE_NOTE}{since}\n"),
            (None, None) => text += FIRMWARE_NOTE,
            (None, Some(time)) => text += &format!("{OLDER_NOTE}{time}\n"),
        }
        if note.boot {
            text += BOOT_NOTE;
        }
        crate::prefs::save_text(&expand_tilde_path(&self.sapp_backup_dir), WRITE_NOTE, &text)?;
        let path = self.write_marker();
        self.stale_notes.retain(|stale| *stale != path);
        self.show_note(Some(note));
        Ok(())
    }

    fn show_note(&mut self, note: Option<&Note>) {
        self.settings_open = note.and_then(|n| n.settings.clone());
        self.older_note = note.and_then(|n| n.older.clone());
        self.write_open = note.is_some();
        self.boot_alarm = note.is_some_and(|n| n.boot);
    }

    /// A drive that is gone now would bring the note back later, so it is tried again.
    fn delete_note(&mut self, path: PathBuf) {
        if !deleted(&path) {
            self.stale_notes.push(path);
        }
    }

    fn delete_stale_notes(&mut self) {
        self.stale_notes.retain(|path| !deleted(path));
    }

    pub fn forget_unfinished_write(&mut self) {
        self.unfinished_write = false;
        self.show_note(None);
        self.delete_note(self.write_marker());
    }

    /// Reading or writing the camera. Everything else is locked meanwhile.
    pub fn transferring(&self) -> bool {
        self.sapp_job
            .as_ref()
            .is_some_and(|j| j.running && j.kind.moves_data())
    }

    fn must_confirm_close(&self) -> bool {
        !self.allow_close && (self.is_sapp_running() || self.running_build().is_some())
    }

    /// Hold back every way of closing the app while it is busy.
    fn guard_close(&mut self, ctx: &egui::Context) {
        let busy = self.must_confirm_close();
        crate::platform::set_busy(busy);
        let quit = crate::platform::quit_asked();
        let close = ctx.input(|i| i.viewport().close_requested());
        if !busy {
            self.close_ask = None;
            return;
        }
        if close {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
        }
        if (close || quit) && self.close_ask.is_none() {
            self.close_ask = Some(false);
            self.close_sure = false;
            // A question in a minimized or hidden window is not seen.
            for command in [
                egui::ViewportCommand::Minimized(false),
                egui::ViewportCommand::Visible(true),
                egui::ViewportCommand::Focus,
            ] {
                ctx.send_viewport_cmd(command);
            }
        }
    }

    fn dialog_open(&self) -> bool {
        !self.agreed
            || self.close_ask.is_some()
            || self.unfinished_write
            || !self.folder_chosen
            || self.sapp_review.is_some()
            || self.drive_ask.is_some()
            || self.snor_caution.is_some()
            || self.snor_unclear.is_some()
            || self.sha_check.is_some()
            || self.unusable_eg.is_some()
            || self.fw_copy_review
            || self.gpt_open
            || self.sd_backup_ask
    }

    /// While the bootloader alarm is set, no other question may open over it.
    fn close_questions(&mut self) {
        self.close_review();
        self.drive_ask = None;
        self.snor_caution = None;
        self.snor_unclear = None;
        self.sha_check = None;
        self.unusable_eg = None;
        self.fw_copy_review = false;
        self.gpt_open = false;
        self.sd_backup_ask = false;
    }

    fn language_changed(&mut self) {
        // These lines are already written in the earlier language.
        self.status_hint = None;
        self.sapp_pick = None;
        self.snor_pick = None;
        self.mark_prefs_changed();
        self.invalidate_review();
    }

    fn toggle_theme(&mut self, ctx: &egui::Context) {
        self.dark_mode = !self.dark_mode;
        theme::apply_theme(ctx, self.dark_mode);
        self.mark_prefs_changed();
    }
}

/// The pages are made for this size and larger ones, in points.
const SMALLEST_PAGE: egui::Vec2 = egui::vec2(1024., 720.);

/// Draw everything smaller while the window is too small for the pages, so that nothing is cut off.
/// The zoom that the user chose with Ctrl + and Ctrl − comes back when there is room for it.
fn fit_pages(ctx: &egui::Context) {
    let now = ctx.zoom_factor();
    let most = (ctx.screen_rect().size() * now / SMALLEST_PAGE).min_elem();
    if !(0.1..).contains(&most) {
        return; // minimized
    }
    let id = egui::Id::new("fit_pages");
    let (mut wish, set): (f32, f32) = ctx.data(|d| d.get_temp(id)).unwrap_or((1., now));
    if now > set {
        wish = wish.max(now);
    } else if now < set {
        wish = now;
    }
    let zoom = wish.min(most);
    // Small steps would only cost pictures.
    let zoom = if (zoom - now).abs() < 0.002 { now } else { zoom };
    ctx.data_mut(|d| d.insert_temp(id, (wish, zoom)));
    if zoom != now {
        ctx.set_zoom_factor(zoom);
        ctx.request_discard("The window size changed");
    }
}

impl eframe::App for RepackerApp {
    /// The last chance for a note that another program held open. The next start would warn about it.
    #[cfg(windows)]
    fn on_exit(&mut self) {
        self.delete_stale_notes();
    }

    /// The same with the parameter of the OpenGL renderer.
    #[cfg(not(windows))]
    fn on_exit(&mut self, _gl: Option<&eframe::glow::Context>) {
        self.delete_stale_notes();
    }

    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        fit_pages(ctx);
        self.poll_workers(ctx);
        self.guard_close(ctx);
        let transferring = self.transferring();
        motion::set_reduce_motion(
            ctx,
            self.reduce_motion || self.is_sapp_running() || self.running_build().is_some(),
        );
        // A dialog blocks the mouse, but screen readers and automation could still press what is behind it.
        let behind_dialog = self.dialog_open();
        let locked = transferring || behind_dialog;
        if !self.is_sapp_running() && !self.dialog_open() && !self.boot_alarm {
            self.handle_dropped_files(ctx);
        }

        // Keyboard interactions: Cmd/Ctrl + 1..5 to switch steps, Esc to dismiss toast
        let mut toggle_theme = false;
        let mut jump = None;
        ctx.input_mut(|i| {
            for (n, key) in [
                egui::Key::Num1,
                egui::Key::Num2,
                egui::Key::Num3,
                egui::Key::Num4,
                egui::Key::Num5,
            ]
            .into_iter()
            .enumerate()
            {
                if i.consume_key(egui::Modifiers::COMMAND, key)
                    || i.consume_key(egui::Modifiers::CTRL, key)
                {
                    jump = Some(n);
                }
            }
            toggle_theme = i.consume_key(
                egui::Modifiers::COMMAND | egui::Modifiers::SHIFT,
                egui::Key::D,
            ) || i
                .consume_key(egui::Modifiers::CTRL | egui::Modifiers::SHIFT, egui::Key::D);
            if i.key_pressed(egui::Key::Escape) {
                self.status_hint = None;
            }
        });
        if toggle_theme && !transferring {
            self.toggle_theme(ctx);
        }
        if let Some(step) = jump.and_then(|n| self.top_steps().get(n).copied()) {
            if step.open && !locked && !self.dialog_open() {
                self.go(step.go);
            }
        }

        // Precompute live Studio Shell telemetry shared by Header Stepper & Inspector Rail
        let resolved = self.resolve_current_banks();
        let active_mods = resolved
            .as_ref()
            .map(|r| r.total_features)
            .unwrap_or_default();
        let total_mods = self.lib_info.features.len().max(active_mods);
        let af_on = self.selected_optional_banks.contains(AF_BANK_ID);
        let af_slots_active = self.active_af_slot_count();
        let w2_end = resolved
            .as_ref()
            .map(|r| r.effective_w2_end)
            .unwrap_or(W2_STOCK_END);
        let rendered = (self.tab, self.build_fw_custom_eg);
        let in_install_step = matches!(self.tab, ActiveTab::SappFlash | ActiveTab::BuildEg);

        // 1. Top Studio Header & Interactive 3-Step Stepper Bar
        let recovery = self.sapp_recovery_mode;
        egui::TopBottomPanel::top("studio_header")
            .frame(
                Frame::new()
                    .fill(if recovery {
                        StatusTone::Warn.bg()
                    } else {
                        theme::panel()
                    })
                    .stroke(Stroke::new(1.0_f32, theme::hair_strong()))
                    .inner_margin(Margin::symmetric(20, 12)),
            )
            .show(ctx, |ui| {
                if locked {
                    ui.disable();
                }
                ui.horizontal(|ui| {
                    // Left: Compact Studio Emblem + Brand + Release Badge
                    widgets::studio_emblem_compact(ui);
                    // The version of a test build is longer.
                    let compact = ui.available_width() < if crate::TEST_LABEL.is_empty() { 1040. } else { 1300. };
                    ui.vertical(|ui| {
                        ui.spacing_mut().item_spacing.y = 1.0;
                        ui.horizontal(|ui| {
                            ui.label(
                                RichText::new("Zf Studio")
                                    .font(egui::FontId::proportional(17.5))
                                    .strong()
                                    .color(theme::engrave()),
                            );
                            if !compact {
                                widgets::status_pill(ui, &crate::app_version(), StatusTone::Locked);
                            }
                        });
                        ui.label(
                            RichText::new("Nikon Zf · C 3.01")
                                .font(egui::FontId::proportional(11.5))
                                .color(theme::graphite()),
                        );
                    });

                    ui.add_space(if ui.available_width() < 880. { 0. } else { 18. });

                    // Center: Interactive 3-Step Horizontal Stepper
                    let mods_badge = format!("{active_mods}/{total_mods}");
                    let af_badge = if !af_on {
                        t("Stock").to_string()
                    } else {
                        format!("{af_slots_active}/7")
                    };
                    // Narrow windows show the step names only.
                    let wide = ctx.screen_rect().width() >= 1240.;
                    let mut go = None;
                    for (i, step) in self.top_steps().into_iter().enumerate() {
                        if i > 0 && wide {
                            widgets::stepper_connector(ui);
                        }
                        let badge = match step.go {
                            Go::Tab(ActiveTab::ModStudio) if wide => mods_badge.as_str(),
                            Go::Tab(ActiveTab::AfModels) if wide => af_badge.as_str(),
                            _ => "",
                        };
                        ui.add_enabled_ui(step.open, |ui| {
                            let pill = widgets::studio_stepper_pill(
                                ui,
                                step.label,
                                &(i + 1).to_string(),
                                t(step.label),
                                badge,
                                step.active,
                                step.done,
                            )
                            .on_disabled_hover_text(t("Finish the step before this one first."));
                            if pill.clicked() {
                                go = Some(step.go);
                            }
                        });
                    }
                    if let Some(target) = go {
                        self.go(target);
                    }

                    // Right: Theme Toggle + Compact Tools Menu
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if widgets::theme_toggle_compact(ui, self.dark_mode) {
                            self.toggle_theme(ctx);
                        }
                        ui.add_space(4.0);
                        let tools = ui.menu_button(
                            RichText::new(t("Tools ▼"))
                                .font(egui::FontId::proportional(13.0))
                                .color(theme::engrave()),
                            |ui| {
                                widgets::popup(ui);
                                ui.set_min_width(210.0);
                                if widgets::menu_action(ui, t("Auto-Find Local Files")).clicked() {
                                    self.refresh_sd_volumes();
                                    self.find_nearby(ctx);
                                    ui.close_menu();
                                }
                                if widgets::menu_action(ui, t("Recovery · Restore firmware (EG)…")).clicked() {
                                    self.resume_recovery();
                                    ui.close_menu();
                                }
                                if widgets::menu_action(ui, t("Advanced recovery (SNOR + EG)…")).clicked() {
                                    if self.boot_alarm {
                                        self.enter_recovery(true);
                                    } else {
                                        self.snor_caution = Some(false);
                                    }
                                    ui.close_menu();
                                }
                                ui.separator();
                                if widgets::menu_action(ui, t("Open Backup Folder")).clicked() {
                                    self.reveal_backups();
                                    ui.close_menu();
                                }
                                if widgets::menu_action(ui, t("Check a file (SHA-256)…")).clicked() {
                                    self.sha_check = Some(ShaCheck::default());
                                    ui.close_menu();
                                }
                                if widgets::menu_action(ui, t("Format a card back to GPT…")).clicked() {
                                    self.open_gpt();
                                    ui.close_menu();
                                }
                                if widgets::menu_action(ui, t("Refresh USB SAPP Ports")).clicked()
                                    && !self.is_sapp_running()
                                {
                                    self.refresh_sapp_usb_ports();
                                    ui.close_menu();
                                }
                                ui.separator();
                                let rm_label = if self.reduce_motion {
                                    t("Disable Reduce Motion")
                                } else {
                                    t("Enable Reduce Motion")
                                };
                                if widgets::menu_action(ui, rm_label).clicked() {
                                    self.reduce_motion = !self.reduce_motion;
                                    motion::set_reduce_motion(ctx, self.reduce_motion);
                                    self.mark_prefs_changed();
                                    ui.close_menu();
                                }
                            },
                        );
                        widgets::feedback(ui, &tools.response);
                    });
                });
            });

        // Recovery must never look like the normal mode, and the way back is always in view.
        if recovery {
            let mut leave = false;
            let bottom = ctx.available_rect().top();
            let banner = egui::TopBottomPanel::top("recovery_banner")
                .frame(
                    Frame::new()
                        .fill(StatusTone::Warn.fg())
                        .inner_margin(Margin::symmetric(20, 12)),
                )
                .show(ctx, |ui| {
                    if behind_dialog {
                        ui.disable();
                    }
                    let ink = StatusTone::Warn.bg();
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        leave = widgets::outline_cta(
                            ui,
                            t("← Back to normal mode"),
                            !self.is_sapp_running(),
                        )
                        .clicked();
                        ui.with_layout(egui::Layout::top_down(egui::Align::Min), |ui| {
                            for (text, size) in [
                                (
                                    if self.snor_mode {
                                        "RECOVERY MODE · settings and firmware (SNOR + EG)"
                                    } else {
                                        "RECOVERY MODE · firmware only (EG)"
                                    },
                                    19.0,
                                ),
                                ("This is not the normal install. You only put a saved firmware back, and no mods are installed.", 14.0),
                            ] {
                                ui.add(
                                    egui::Label::new(
                                        RichText::new(t(text))
                                            .font(egui::FontId::new(size, theme::bold()))
                                            .color(ink),
                                    )
                                    .wrap(),
                                );
                            }
                        });
                    });
                });
            if (banner.response.rect.top() - bottom).abs() > 0.5 {
                ctx.request_discard("Measure recovery banner");
            }
            if leave {
                self.set_recovery_mode(false);
            }
        }

        // 2. Fixed Bottom Machined Baseplate Footer + Full-Width Big Red Disclaimer Bar
        egui::TopBottomPanel::bottom("baseplate_footer")
            .frame(
                Frame::new()
                    .fill(theme::body())
                    .inner_margin(Margin::same(0)),
            )
            .exact_height(theme::BASEPLATE_HEIGHT)
            .show(ctx, |ui| {
                if locked {
                    ui.disable();
                }
                ui.horizontal(|ui| {
                    ui.add_space(8.);
                    if theme::locale::selector(ui) {
                        self.language_changed();
                    }
                    widgets::baseplate_footer(
                        ui,
                        &crate::app_version(),
                        t(crate::platform::SHORTCUTS),
                    );
                });
            });

        // A backup only reads, so it carries no warning.
        let only_reads = self.tab == ActiveTab::SappFlash
            && !self.sapp_recovery_mode
            && matches!(self.usb_step, UsbStep::Backup | UsbStep::Verify);
        if !only_reads {
            let disclaimer_bottom = ctx.available_rect().bottom();
            let disclaimer = egui::TopBottomPanel::bottom("disclaimer_bar")
                .frame(
                    Frame::new()
                        .fill(theme::DISCLAIMER_BANNER)
                        .stroke(Stroke::new(2.0_f32, theme::DISCLAIMER_BORDER))
                        .inner_margin(Margin::symmetric(20, 9)),
                )
                .show(ctx, |ui| {
                    ui.with_layout(egui::Layout::top_down(egui::Align::Center), |ui| {
                        ui.add(
                            egui::Label::new(
                                RichText::new(t(widgets::DISCLAIMER_COPY))
                                    .font(egui::FontId::new(16.0, theme::bold()))
                                    .color(theme::DISCLAIMER_TEXT),
                            )
                            .wrap(),
                        );
                    });
                });
            if (disclaimer.response.rect.bottom() - disclaimer_bottom).abs() > 0.5 {
                ctx.request_discard("Measure disclaimer bar");
            }
        }

        // 3. Persistent Right-Side Live Build Summary Inspector Rail
        egui::SidePanel::right("studio_inspector_rail")
            .resizable(false)
            .exact_width(theme::INSPECTOR_RAIL_WIDTH)
            .frame(
                Frame::new()
                    .fill(theme::body())
                    .inner_margin(Margin::symmetric(16, 17)),
            )
            .show(ctx, |ui| {
                // Pinned bottom CTA area inside the Inspector Rail
                let bottom = ui.available_rect_before_wrap().bottom();
                let controls = egui::TopBottomPanel::bottom("inspector_cta_footer")
                    .frame(Frame::new().fill(theme::body()).inner_margin(Margin {
                        left: 0,
                        right: 0,
                        top: 10,
                        bottom: 0,
                    }))
                    .show_inside(ui, |ui| {
                        if locked {
                            ui.disable();
                        }
                        ui.vertical_centered(|ui| match self.tab {
                            ActiveTab::ModStudio => {
                                if widgets::primary_shutter_cta(ui, t("Next · AF Models"), true)
                                    .clicked()
                                {
                                    self.set_tab(ActiveTab::AfModels);
                                }
                            }
                            ActiveTab::AfModels => {
                                let next = if self.last_install_tab == ActiveTab::BuildEg {
                                    "Next · Build FW"
                                } else {
                                    "Next · Prepare"
                                };
                                if widgets::primary_shutter_cta(ui, t(next), true)
                                    .clicked()
                                {
                                    self.set_tab(self.last_install_tab);
                                }
                                if widgets::secondary_button(ui, t("Back to Mods"), true).clicked()
                                {
                                    self.set_tab(ActiveTab::ModStudio);
                                }
                            }
                            _ if self.sapp_recovery_mode => {
                                let idle = !self.is_sapp_running();
                                if widgets::secondary_button(ui, t("← Back to normal mode"), idle)
                                    .clicked()
                                {
                                    self.set_recovery_mode(false);
                                }
                            }
                            _ => {
                                if widgets::secondary_button(ui, t("Back to AF Models"), true)
                                    .clicked()
                                {
                                    self.set_tab(ActiveTab::AfModels);
                                }
                            }
                        });
                    });
                if (controls.response.rect.bottom() - bottom).abs() > 0.5 {
                    ctx.request_discard("Measure inspector controls");
                }
                if self.tab != ActiveTab::SappFlash {
                    if let Some(job) = self.sapp_job.as_ref().filter(|job| job.running) {
                        views::sapp_flash::transfer(ui, job, false);
                        if widgets::menu_action(ui, t("View USB transfer")).clicked() {
                            self.set_tab(ActiveTab::SappFlash);
                        }
                    }
                }
                egui::ScrollArea::vertical()
                    .auto_shrink([false; 2])
                    .show(ui, |ui| {
                        if locked {
                            ui.disable();
                        }
                        widgets::flat_panel(ui, |ui| {
                            ui.set_width(ui.available_width());
                            ui.spacing_mut().item_spacing.y = 6.;
                            if self.sapp_recovery_mode {
                                ui.label(RichText::new(t("Recovery")).font(theme::font_title()));
                                ui.separator();
                                let what = if self.snor_mode { "SNOR + EG" } else { "EG" };
                                ui.monospace(what);
                                for text in [
                                    "No mods are installed.",
                                    "No backup is made.",
                                    "The bootloader is never written.",
                                ] {
                                    ui.add(egui::Label::new(t(text)).wrap());
                                }
                                return;
                            }
                            ui.horizontal(|ui| {
                                ui.label(RichText::new(t("Build Summary")).font(theme::font_title()));
                                if resolved.is_some() {
                                    widgets::status_pill(
                                        ui,
                                        &format!("{active_mods} / {total_mods}"),
                                        StatusTone::Pass,
                                    );
                                } else {
                                    ui.colored_label(
                                        theme::verify_fail(),
                                        t("Invalid bank selection"),
                                    );
                                }
                            });
                            ui.separator();
                            ui.strong(t("Selected mod banks"));
                            views::shared::render_active_bank_chips(self, ui);
                            ui.separator();
                            ui.horizontal(|ui| {
                                let link = ui.link(t("AF Models"));
                                widgets::feedback(ui, &link);
                                if link.clicked() {
                                    self.set_tab(ActiveTab::AfModels);
                                }
                                let status = if af_on {
                                    fill("Custom ({}/7 upgraded)", &[&af_slots_active])
                                } else {
                                    t("Stock AF").into()
                                };
                                widgets::status_pill(
                                    ui,
                                    &status,
                                    if af_on {
                                        StatusTone::Pass
                                    } else {
                                        StatusTone::Neutral
                                    },
                                );
                            });
                            ui.separator();
                            if resolved.is_some() {
                                widgets::w2_capacity_meter(ui, w2_end, W2_STOCK_END, W2_LIMIT);
                            }
                            ui.separator();
                            ui.strong(t("Target version & output"));
                            let target = if self.last_install_tab == ActiveTab::SappFlash {
                                format!("SAPP USB ({})", self.sapp_eg_version)
                            } else {
                                fill("SD Package ({})", &[&self.build_version()])
                            };
                            ui.monospace(target);
                        });
                    });
            });

        // 4. Pinned Bottom Porcelain Action Dock (shown on Step 3 Install views for full-width progress & safety controls)
        if in_install_step || self.boot_alarm {
            let bottom = ctx.available_rect().bottom();
            let dock = egui::TopBottomPanel::bottom("shutter_dock")
                .frame(
                    Frame::new()
                        .fill(theme::panel())
                        .stroke(Stroke::new(1.0_f32, theme::hair_strong()))
                        .inner_margin(Margin::symmetric(24, 14)),
                )
                .show(ctx, |ui| {
                    if behind_dialog {
                        ui.disable();
                    }
                    match self.tab {
                        // Every other page gives advice that is wrong now.
                        _ if self.boot_alarm => views::sapp_flash::boot_dock(self, ui),
                        ActiveTab::SappFlash => views::sapp_flash::dock(self, ctx, ui),
                        ActiveTab::BuildEg => views::build_fw::dock(self, ctx, ui, resolved.is_some()),
                        ActiveTab::ModStudio | ActiveTab::AfModels => {}
                    }
                });
            if (dock.response.rect.bottom() - bottom).abs() > 0.5 {
                ctx.request_discard("Measure install dock");
            }
        }

        // Main Scrollable Workspace
        egui::CentralPanel::default()
            .frame(
                Frame::new()
                    .fill(if recovery {
                        theme::lerp_color(theme::body(), StatusTone::Warn.bg(), 0.45)
                    } else {
                        theme::body()
                    })
                    .inner_margin(Margin::symmetric(20, 16)),
            )
            .show(ctx, |ui| {
                if behind_dialog {
                    ui.disable();
                }
                // Keep the previous text until its closing clip reaches zero.
                let visible = self.status_hint.is_some();
                if visible && self.displayed_hint != self.status_hint {
                    self.displayed_hint.clone_from(&self.status_hint);
                }
                let mut painted = false;
                motion::reveal(ui, egui::Id::new("studio_notice"),visible,motion::TOAST,|ui| {
                    let Some((ok,msg)) = &self.displayed_hint else {return};
                    painted = true;
                    let ok = *ok;
                    let mut dismiss = false;
                    Frame::new()
                        .fill(theme::panel())
                        .stroke(Stroke::new(1_f32,if ok {theme::hair_strong()} else {theme::verify_warn()}))
                        .corner_radius(theme::radius_button())
                        .inner_margin(Margin::symmetric(12, 8))
                        .show(ui, |ui| {
                            ui.horizontal(|ui| {
                                widgets::status_pill(
                                    ui,
                                    if ok { t("INFO") } else { t("WARN") },
                                    if ok { StatusTone::Neutral } else { StatusTone::Warn },
                                );
                                ui.allocate_ui_with_layout(
                                    egui::vec2((ui.available_width()-152.).max(120.),24.),
                                    egui::Layout::top_down(egui::Align::Min),
                                    |ui| {
                                        egui::ScrollArea::vertical()
                                            .id_salt("notice_text")
                                            .max_height(96.)
                                            .auto_shrink([false, true])
                                            .show(ui, |ui| {
                                                ui.add(egui::Label::new(RichText::new(msg).font(theme::font_body_sm())).wrap());
                                            });
                                    },
                                );
                                ui.with_layout(
                                    egui::Layout::right_to_left(egui::Align::Center),
                                    |ui| {
                                        if widgets::chip_button(ui, t("DISMISS [ESC]"), false).clicked() {
                                            dismiss = true;
                                        }
                                    },
                                );
                            });
                        });
                    if visible && dismiss {
                        self.status_hint = None;
                    }
                    ui.add_space(10.);
                });
                if !painted && !visible {self.displayed_hint = None;}

                let hovering_files = !self.boot_alarm && ctx.input(|i| !i.raw.hovered_files.is_empty());
                motion::reveal(ui,egui::Id::new("drop_hint"),hovering_files,motion::SHEET,|ui| {
                    Frame::new()
                        .fill(theme::panel())
                        .stroke(Stroke::new(1.5_f32, theme::terracotta()))
                        .corner_radius(theme::radius_bubble())
                        .inner_margin(Margin::symmetric(16, 10))
                        .show(ui, |ui| {
                            ui.label(
                                RichText::new(
                                    t("Drop firmware, 128 MiB NOR backup, .eg.bin, key JSON, or folder to auto-route"),
                                )
                                .font(theme::font_body_sm())
                                .strong()
                                .color(theme::engrave()),
                            );
                        });
                    ui.add_space(8.);
                });

                // The selector stays in the same coordinate system across both scroll areas.
                let choose_route = !self.boot_alarm
                    && (self.tab == ActiveTab::BuildEg
                        || self.tab == ActiveTab::SappFlash
                            && !self.sapp_recovery_mode
                            && matches!(self.usb_step, UsbStep::Card | UsbStep::Connect));
                if choose_route {
                    let usb = self.tab == ActiveTab::SappFlash;
                    if let Some(next) = widgets::install_mode_switcher(ui,usb) {
                        if next {
                            self.set_tab(ActiveTab::SappFlash);
                        } else {
                            self.open_sd_build();
                        }
                    }
                    ui.add_space(8.);
                }
                let route = ("workspace", self.tab as u8, self.build_fw_custom_eg);
                egui::ScrollArea::vertical()
                    .auto_shrink([false; 2])
                    .id_salt(route)
                    .show(ui, |ui| {
                        let arrival = motion::arrival(ui,egui::Id::new(route),motion::CARD);
                        ui.multiply_opacity(0.84 + 0.16 * arrival);
                        match self.tab {
                            _ if self.boot_alarm => views::sapp_flash::boot_page(ui),
                            ActiveTab::ModStudio => views::mod_studio::render(self, ui),
                            ActiveTab::AfModels => views::af_models::render(self, ui),
                            ActiveTab::SappFlash => views::sapp_flash::render(self, ctx, ui),
                            ActiveTab::BuildEg => views::build_fw::render(self, ctx, ui, resolved.as_ref()),
                        }
                    });
            });

        if rendered != (self.tab, self.build_fw_custom_eg) {
            ctx.request_discard("Synchronize navigation, inspector and dock");
        }
        self.flush_prefs();
        if self.boot_alarm {
            self.close_questions();
        }
        if self.close_ask.is_some() {
            views::shared::close_dialog(self, ctx);
        } else if !self.agreed {
            views::shared::agreement(self, ctx);
        } else if !self.folder_chosen {
            views::shared::folder_dialog(self, ctx);
        } else if self.snor_caution.is_some() {
            views::sapp_flash::snor_caution(self, ctx);
        } else if self.snor_unclear.is_some() {
            views::sapp_flash::snor_unclear(self, ctx);
        } else if self.unfinished_write {
            views::sapp_flash::unfinished(self, ctx);
        } else if self.drive_ask.is_some() {
            views::shared::drive_dialog(self, ctx);
        } else if self.sapp_review.is_some() {
            views::sapp_flash::review(self, ctx);
        } else if self.unusable_eg.is_some() {
            views::sapp_flash::unusable_eg(self, ctx);
        } else if self.sha_check.is_some() {
            views::shared::sha_dialog(self, ctx);
        } else if self.gpt_open {
            views::shared::gpt_dialog(self, ctx);
        } else if self.sd_backup_ask {
            views::build_fw::backup_advice(self, ctx);
        } else if self.fw_copy_review {
            views::build_fw::copy_review(self, ctx, resolved.is_some());
        }
        // Four pictures a second show the progress and the elapsed time. More would cost the processor time
        // that the USB reader needs. The end of a job and every input wake the window at once.
        if self.mod_build.running() || self.eg_build.running() || self.is_sapp_running() {
            ctx.request_repaint_after(std::time::Duration::from_millis(250));
        } else if self.tab == ActiveTab::SappFlash || self.write_open {
            ctx.request_repaint_after(std::time::Duration::from_millis(1500));
        }
    }
}

#[cfg(test)]
mod layout_tests;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn replacing_or_clearing_an_input_invalidates_pending_probes() {
        let mut input = FileInput {
            probing: true,
            ..Default::default()
        };
        let pending = input.generation;
        input.accept(PathClassification {
            path: "new".into(),
            kind: DetectedFileKind::EmptyDirectory,
            summary: String::new(),
        });
        assert_ne!(input.generation, pending);
        assert_eq!(input.path, "new");
        assert!(!input.probing);
        let accepted = input.generation;
        input.invalidate();
        assert_ne!(input.generation, accepted);
        assert!(input.class.is_none());
    }

    #[test]
    fn build_receipt_survives_a_failed_sd_copy() {
        let (tx, rx) = mpsc::channel();
        let mut state = BuildState {
            rx: Some(rx),
            ..Default::default()
        };
        tx.send(BuildMessage::Progress(ProgressEvent {
            step: 2,
            total_steps: 4,
            title: "Build".into(),
            detail: String::new(),
        }))
        .unwrap();
        state.poll();
        assert!(state.running());
        assert_eq!(state.progress, 0.25);
        for phase in [SdStage::Read, SdStage::Write, SdStage::Verify] {
            tx.send(BuildMessage::Staging(phase, 0)).unwrap();
            state.poll();
            assert_eq!(state.progress, 0.);
            tx.send(BuildMessage::Staging(phase, PACKAGE_SIZE as u64 / 2))
                .unwrap();
            state.poll();
            assert!((state.progress - 0.5).abs() < 1e-6);
        }
        tx.send(BuildMessage::Finished(Ok(BuildReceipt {
            version: "03.01.02".into(),
            path: "package.bin".into(),
            hash: "test".into(),
            stage: Some(Err("drive unavailable".into())),
        })))
        .unwrap();
        state.poll();
        assert!(!state.running());
        let receipt = state.result.unwrap().unwrap();
        assert_eq!(receipt.path, Path::new("package.bin"));
        assert!(matches!(receipt.stage, Some(Err(_))));
    }

    #[test]
    fn worker_failure_and_disconnect_both_release_the_dock() {
        for send_error in [true, false] {
            let (tx, rx) = mpsc::channel();
            let mut state = BuildState {
                rx: Some(rx),
                ..Default::default()
            };
            if send_error {
                tx.send(BuildMessage::Finished(Err("failed".into())))
                    .unwrap();
            }
            drop(tx);
            state.poll();
            assert!(!state.running());
            assert!(matches!(state.result, Some(Err(_))));
        }
    }

    #[test]
    fn manual_hex_key_boxes_validate_format_and_scrub_on_clear() {
        let ctx = egui::Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx);
        let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
        app.set_key_entry_mode(KeyEntryMode::ManualHex);
        assert!(!app.is_keys_ready());
        assert!(app.current_key_input().is_none());

        app.manual_aes_key = "00112233445566778899aabbccddeeff0123456789abcdef0123456789abcdef".into();
        app.manual_ctr_iv = "aabbccddeeff00112233445566778899".into();
        app.manual_k8_hex = "112233445566778".into(); // 15 chars -> incomplete
        assert!(!app.is_keys_ready());

        app.manual_k8_hex.push('8'); // 16 chars -> complete
        assert!(app.is_keys_ready());
        assert!(app.keys_allow_build());
        app.key_validation = KeyValidationUiState::Running;
        assert!(!app.keys_allow_build());
        app.key_validation = KeyValidationUiState::Done(Err("failed".into()));
        assert!(app.is_keys_ready()); // Retry remains possible.
        assert!(!app.keys_allow_build());
        app.clear_slot(ProbeSlot::Stock);
        assert!(app.keys_allow_build());
        let input = app.current_key_input().expect("must produce InlineAes256Ctr");
        assert!(matches!(input, KeyMaterialInput::InlineAes256Ctr { .. }));
        let dbg = format!("{input:?}");
        assert!(!dbg.contains("00112233") && !dbg.contains("aabbccdd") && !dbg.contains("11223344"));

        app.clear_key_inputs();
        assert!(!app.is_keys_ready());
        assert!(app.manual_aes_key.is_empty() && app.manual_ctr_iv.is_empty() && app.manual_k8_hex.is_empty());
    }

    #[test]
    fn bank_toggles_include_and_exclude_v058_mods() {
        let ctx = egui::Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx);
        let mut app = RepackerApp::from_prefs(
            &cc,
            UserPrefs {
                selected_optional_banks: Some(Vec::new()),
                ..UserPrefs::default()
            },
            vec![],
            vec![],
        );

        let all_v058 = [
            "45-clean-nef-grain",
            "46-vertical-video",
            "47-spaf-subject-detection",
            "48-date-stamp",
            "49-imenu-page2",
            "50-face-priority",
            "51-ai-af",
        ];
        let base = app.resolve_current_banks().expect("base banks resolve");
        assert!(all_v058
            .iter()
            .all(|id| !base.resolved_features.iter().any(|f| f == id)));

        let cases: &[(&str, &[&str])] = &[
            ("photo-shooting", &["48-date-stamp"]),
            ("video-log", &["46-vertical-video"]),
            (
                "focus-lens",
                &[
                    "47-spaf-subject-detection",
                    "50-face-priority",
                    "51-ai-af",
                ],
            ),
            (
                "controls-picctrl",
                &["45-clean-nef-grain", "49-imenu-page2"],
            ),
        ];
        for &(bank_id, expected_ids) in cases {
            app.toggle_optional_bank(bank_id, true);
            let on = app.resolve_current_banks().expect("bank on resolves");
            for &fid in expected_ids {
                assert!(
                    on.resolved_features.iter().any(|f| f == fid),
                    "{bank_id} enabled should include {fid}"
                );
            }
            for &fid in &all_v058 {
                if !expected_ids.contains(&fid) {
                    assert!(
                        !on.resolved_features.iter().any(|f| f == fid),
                        "{bank_id} enabled should not include {fid}"
                    );
                }
            }

            app.toggle_optional_bank(bank_id, false);
            let off = app.resolve_current_banks().expect("bank off resolves");
            for &fid in expected_ids {
                assert!(
                    !off.resolved_features.iter().any(|f| f == fid),
                    "{bank_id} disabled should exclude {fid}"
                );
            }
        }
    }
}

impl Drop for RepackerApp {
    fn drop(&mut self) {
        self.scrub_manual_keys();
    }
}

#[cfg(test)]
mod sapp_tests;
