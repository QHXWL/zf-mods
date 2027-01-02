use crate::sapp_guard::{check_preflight, check_probe, CheckedWrite, FlashPlan};
use crate::theme::locale::{fill, t};
#[cfg(test)]
use std::fs;
use std::io::{BufReader, Read};
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::mpsc::{self, Receiver};
use std::thread;
use std::time::Instant;

use eframe::egui;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SappJobKind {
    Probe,
    BackupOnly,
    VerifyBackup,
    StageSappLed,
    PreflightFlash,
    ApplyFlash,
    RecoverEg,
}

impl SappJobKind {
    /// Long reads and writes. The page shows their log and progress while they run.
    pub fn moves_data(self) -> bool {
        !matches!(self, Self::Probe | Self::StageSappLed)
    }

    pub fn label(self) -> &'static str {
        match self {
            Self::Probe => "Check connection",
            Self::BackupOnly => "Back up",
            Self::VerifyBackup => "Compare with the camera",
            Self::StageSappLed => "Copy SAPPLED.BIN",
            Self::PreflightFlash => "Check without writing",
            Self::ApplyFlash => "Write and verify",
            Self::RecoverEg => "Restore and verify",
        }
    }

    pub fn is_full_flash(self) -> bool {
        matches!(self, Self::ApplyFlash | Self::RecoverEg)
    }
}

/// The helper ends with this line when an error came before the first change.
const BOOT_CHANGED: &str = "The bootloader has changed.";
pub const NOTHING_WRITTEN: &str = "Nothing was written to the camera.";
/// The helper starts its last line with this when the final comparison could not run.
pub const ALL_WRITTEN: &str = "All units were written";
/// The final comparison ran and found a difference. The helper's own words.
const DIFFERS: &str = "The final check found a difference";
const SETTINGS_DIFFER: &str = "and the settings may be wrong too";
/// Alone, or in a line after wrong settings.
const OUTSIDE_DIFFERS: &str = "difference outside the firmware";
/// Checksums of everything but the firmware, as the write should leave it.
const REST: &str = "[AFTER WRITE] ";

#[derive(Debug, Clone)]
pub enum SappJobEvent {
    Checked(CheckedWrite),
    Rejected(&'static str),
    Probed(String, Option<String>),
    BackedUp(crate::sapp_guard::BackupInfo),
    Line(String),
    Finished {
        kind: SappJobKind,
        success: bool,
        exit_code: i32,
    },
}

pub use crate::platform::detect_usb_sapp_ports;

/// Parse `"X/Y"` integers inside a line fragment (e.g. `chunk 4/8` or `[ 14/24]`).
fn parse_slash_pair(s: &str) -> Option<(u64, u64)> {
    let (left, right) = s.split_once('/')?;
    let a: u64 = left
        .trim_end()
        .rsplit(|c: char| !c.is_ascii_digit())
        .next()?
        .parse()
        .ok()?;
    let b: u64 = right
        .trim_start()
        .split(|c: char| !c.is_ascii_digit())
        .next()?
        .parse()
        .ok()?;
    if b > 0 && a <= b {
        Some((a, b))
    } else {
        None
    }
}

/// Extract a JSON string value from a single formatted line like `"tty": "/dev/cu.usbmodem1401",`.
fn extract_json_str_field(line: &str, key: &str) -> Option<String> {
    let needle = format!("\"{key}\":");
    let (_, rest) = line.split_once(&needle)?;
    let rest = rest.trim();
    let after_open = rest.strip_prefix('"')?;
    let end = after_open.find('"')?;
    Some(after_open[..end].to_string())
}

fn stream_lines(input: impl Read, mut emit: impl FnMut(String)) {
    let mut record = Vec::new();
    for byte in BufReader::new(input).bytes().map_while(Result::ok) {
        if matches!(byte, b'\r' | b'\n') {
            if !record.is_empty() {
                emit(String::from_utf8_lossy(&record).into_owned());
                record.clear();
            }
        } else {
            record.push(byte);
        }
    }
    if !record.is_empty() {
        emit(String::from_utf8_lossy(&record).into_owned());
    }
}

#[derive(Debug, Clone)]
pub struct StageProgress {
    pub title: &'static str,
    pub progress: f32,
    pub measured: bool,
    pub active: bool,
    pub done: bool,
    pub skipped: bool,
    pub detail: String,
}

impl StageProgress {
    fn finish(&mut self, detail: &str) {
        self.progress = 1.;
        self.measured = true;
        self.done = true;
        self.detail = detail.into();
    }

    pub fn percentage(&self) -> Option<String> {
        (self.measured && !self.skipped)
            .then(|| format!("{:.1}%", (f64::from(self.progress) * 1000.).floor() / 10.))
    }

    fn pending(title: &'static str) -> Self {
        Self {
            title,
            progress: 0.0,
            measured: false,
            active: false,
            done: false,
            skipped: false,
            detail: "Waiting".to_string(),
        }
    }
}

pub struct SappBackgroundJob {
    pub checked: Option<CheckedWrite>,
    pub backup: Option<crate::sapp_guard::BackupInfo>,
    /// The helper's own explanation of a failure.
    pub error: String,
    /// What the camera should hold beside the firmware after this write.
    pub rest: Option<String>,
    pub rejection: Option<&'static str>,
    phase_started: Instant,
    pub stages: [StageProgress; 3],
    pub kind: SappJobKind,
    pub label: String,
    pub rx: Receiver<SappJobEvent>,
    pub log_lines: Vec<String>,
    pub running: bool,
    pub last_success: Option<bool>,
    pub capture_status: Option<&'static str>,
    pub round1_passed: bool,
    pub round2_passed: bool,
    /// The backup folder was gone during the write. The check passed without its files.
    pub files_not_saved: bool,
    pub session_backup_dir: Option<PathBuf>,

    // Real-time progress & camera status telemetry
    /// 0 = Connecting, 1 = Round 1 Backup, 2 = Build EG, 3 = Writing NOR, 4 = Round 2 Readback, 5 = Done
    pub phase_index: u8,
    pub phase_title: String,
    pub phase_detail: String,
    pub is_writing_nor: bool,
    pub started_at: Instant,
    pub finished_elapsed_s: Option<f32>,
    pub detected_tty: Option<String>,
    pub detected_version: Option<String>,
}

impl SappBackgroundJob {
    pub fn spawn(
        ctx: egui::Context,
        kind: SappJobKind,
        program: PathBuf,
        mut args: Vec<String>,
        cwd: PathBuf,
        plan: Option<FlashPlan>,
    ) -> Self {
        let (tx, rx) = mpsc::channel::<SappJobEvent>();

        thread::spawn(move || {
            // A Mac also naps during a card job. Windows stays as it was.
            let _awake = (cfg!(target_os = "macos") || kind != SappJobKind::StageSappLed)
                .then(crate::platform::AwakeGuard::acquire);
            let mut idx = 0;
            while idx + 1 < args.len() {
                if args[idx] == "--tty" {
                    args[idx + 1] = crate::platform::normalize_tty(&args[idx + 1]);
                    idx += 2;
                } else {
                    idx += 1;
                }
            }
            let reject = |reason| {
                let _ = tx.send(SappJobEvent::Rejected(reason));
                let _ = tx.send(SappJobEvent::Finished {
                    kind,
                    success: false,
                    exit_code: -1,
                });
                ctx.request_repaint();
            };
            let snapshot = if let Some(plan) = &plan {
                let copy = match plan.source.snapshot() {
                    Ok(snapshot) => snapshot,
                    Err(reason) => return reject(reason),
                };
                if let Err(reason) = copy.check_models(plan.keep_unknown_models) {
                    return reject(reason);
                }
                let (name, file) = if plan.build.is_some() {
                    ("--stock-eg", copy.build_source())
                } else {
                    ("--eg", copy.file.as_ref())
                };
                args.extend([name.into(), file.display().to_string()]);
                Some(copy)
            } else {
                None
            };
            // The helper only sees private copies, so a file changed meanwhile has no effect.
            let _snor = match plan.as_ref().and_then(|p| p.snor.as_ref()) {
                Some(snor) => match snor.snapshot() {
                    Ok(copy) => {
                        args.extend(["--snor".into(), copy.display().to_string()]);
                        args.extend(["--expected-snor-sha256".into(), snor.sha256.clone()]);
                        Some(copy)
                    }
                    Err(reason) => return reject(reason),
                },
                None => None,
            };
            let preview = format!(
                "$ {} {}",
                program.display(),
                args.iter()
                    .map(|a| {
                        if a.contains(' ') {
                            format!("\"{a}\"")
                        } else {
                            a.clone()
                        }
                    })
                    .collect::<Vec<_>>()
                    .join(" ")
            );

            let _ = tx.send(SappJobEvent::Line(preview));

            let mut child = match crate::platform::python_command(&program)
                .args(&args)
                .current_dir(&cwd)
                .stdout(Stdio::piped())
                .stderr(Stdio::piped())
                .spawn()
            {
                Ok(c) => c,
                Err(e) => {
                    let msg = format!("ERROR: failed to launch {}: {e}", program.display());
                    let _ = tx.send(SappJobEvent::Line(msg));
                    let _ = tx.send(SappJobEvent::Finished {
                        kind,
                        success: false,
                        exit_code: -1,
                    });
                    ctx.request_repaint();
                    return;
                }
            };

            let stdout = child.stdout.take();
            let stderr = child.stderr.take();

            let tx_err = tx.clone();
            let err_handle = thread::spawn(move || {
                if let Some(se) = stderr {
                    stream_lines(se, |line| {
                        let _ = tx_err.send(SappJobEvent::Line(format!("[stderr] {line}")));
                    });
                }
            });

            // Capture only the final JSON document, independently of the bounded UI log.
            let mut report = String::new();
            if let Some(so) = stdout {
                stream_lines(so, |line| {
                    if matches!(
                    kind,
                    SappJobKind::Probe
                        | SappJobKind::BackupOnly
                        | SappJobKind::VerifyBackup
                        | SappJobKind::PreflightFlash
                ) {
                        if line == "{" {
                            report.clear();
                        }
                        if line == "{" || !report.is_empty() {
                            report.push_str(&line);
                            report.push('\n');
                        }
                    }
                    let _ = tx.send(SappJobEvent::Line(line));
                });
            }

            let _ = err_handle.join();
            let (success, exit_code) = match child.wait() {
                Ok(s) => (s.success(), s.code().unwrap_or(-1)),
                Err(_) => (false, -1),
            };
            if success && matches!(
                    kind,
                    SappJobKind::Probe
                        | SappJobKind::BackupOnly
                        | SappJobKind::VerifyBackup
                        | SappJobKind::PreflightFlash
                ) {
                let doc = serde_json::from_str(&report).unwrap_or(serde_json::Value::Null);
                if kind == SappJobKind::Probe {
                    let tty = args
                        .windows(2)
                        .find(|pair| pair[0] == "--tty")
                        .map_or("", |pair| pair[1].as_str());
                    if let Err(reason) = check_probe(&doc, tty) {
                        return reject(reason);
                    }
                    let _ = tx.send(SappJobEvent::Probed(
                        tty.to_owned(),
                        doc["version"].as_str().map(str::to_owned),
                    ));
                } else if kind == SappJobKind::VerifyBackup {
                    let dir = args
                        .windows(2)
                        .find(|pair| pair[0] == "--backup-session")
                        .map_or("", |pair| pair[1].as_str());
                    if let Err(reason) =
                        crate::sapp_guard::check_verification(&doc, Path::new(dir))
                    {
                        return reject(reason);
                    }
                } else if kind == SappJobKind::BackupOnly {
                    let folder = args
                        .windows(2)
                        .find(|pair| pair[0] == "--backup-dir")
                        .map_or("", |pair| pair[1].as_str());
                    match crate::sapp_guard::check_backup(&doc, Path::new(folder)) {
                        Ok(info) => {
                            let _ = tx.send(SappJobEvent::BackedUp(info));
                        }
                        Err(reason) => return reject(reason),
                    }
                } else if let (Some(plan), Some(copy)) = (&plan, &snapshot) {
                    match check_preflight(plan, &doc, copy) {
                        Ok(checked) => {
                            let _ = tx.send(SappJobEvent::Checked(checked));
                        }
                        Err(reason) => return reject(reason),
                    }
                }
            }
            let _ = tx.send(SappJobEvent::Finished {
                kind,
                success,
                exit_code,
            });
            ctx.request_repaint();
        });

        Self::new(kind, rx)
    }

    pub(crate) fn new(kind: SappJobKind, rx: Receiver<SappJobEvent>) -> Self {
        let label = kind.label().to_string();
        let init_title = match kind {
            SappJobKind::Probe => "Probing SAPP USB camera...".to_string(),
            SappJobKind::StageSappLed => "Staging SAPPLED.BIN onto SD card...".to_string(),
            SappJobKind::BackupOnly | SappJobKind::VerifyBackup => {
                "Connecting & starting 128 MiB NOR backup...".to_string()
            }
            SappJobKind::PreflightFlash => "Connecting & starting Round 1 preflight...".to_string(),
            SappJobKind::ApplyFlash | SappJobKind::RecoverEg => {
                "Connecting to Nikon Zf SAPP USB shell...".to_string()
            }
        };

        let wait = if kind == SappJobKind::StageSappLed {
            "Copying the file and reading it back"
        } else {
            "Waiting for camera USB handshake"
        };
        let mut stages = [
            StageProgress::pending(if kind == SappJobKind::RecoverEg {
                "1/3 · Reading the camera"
            } else {
                "1/3 · Comparing the camera with your backup"
            }),
            StageProgress::pending("2/3 · Writing the firmware"),
            StageProgress::pending("3/3 · Post-Write Verification"),
        ];
        stages[0].active = true;
        stages[0].detail = wait.to_string();

        Self {
            kind,
            checked: None,
            backup: None,
            error: String::new(),
            rest: None,
            rejection: None,
            label,
            rx,
            log_lines: Vec::new(),
            running: true,
            last_success: None,
            capture_status: None,
            round1_passed: false,
            round2_passed: false,
            files_not_saved: false,
            session_backup_dir: None,
            phase_started: Instant::now(),
            stages,
            phase_index: 0,
            phase_title: init_title,
            phase_detail: wait.to_string(),
            is_writing_nor: false,
            started_at: Instant::now(),
            finished_elapsed_s: None,
            detected_tty: None,
            detected_version: None,
        }
    }

    pub fn unconfirmed(&self) -> bool {
        self.kind.is_full_flash() && self.last_success == Some(true) && !self.round2_passed
    }

    /// The job ended before it changed the camera.
    pub fn nothing_written(&self) -> bool {
        self.rejection.is_some() || self.error.contains(NOTHING_WRITTEN)
    }

    /// The one failure after which the camera must stay switched on.
    pub fn boot_changed(&self) -> bool {
        self.error.contains(BOOT_CHANGED)
    }

    /// Every block was written and checked, but the final comparison did not finish.
    pub fn all_written(&self) -> bool {
        self.error.contains(ALL_WRITTEN)
    }

    /// Every block was written, but the camera does not hold what it should.
    pub fn final_difference(&self) -> bool {
        self.error.contains(DIFFERS)
    }

    /// Nothing but the firmware differs.
    pub fn only_firmware_differs(&self) -> bool {
        self.error.contains(&format!("{DIFFERS}."))
    }

    /// An area that no recovery writes differs.
    pub fn outside_differs(&self) -> bool {
        self.error.contains(OUTSIDE_DIFFERS)
    }

    pub fn settings_differ(&self) -> bool {
        self.error.contains(SETTINGS_DIFFER)
    }

    pub fn elapsed_secs(&self) -> f32 {
        self.finished_elapsed_s
            .unwrap_or_else(|| self.started_at.elapsed().as_secs_f32())
    }

    pub fn current_stage(&self) -> &StageProgress {
        &self.stages[self.stage_index()]
    }

    pub fn active_percentage(&self) -> Option<String> {
        if self.phase_index == 2 && self.round1_passed && self.kind.is_full_flash() {
            // The completed read remains visible in row one. Build has its own step text.
            None
        } else {
            self.current_stage().percentage()
        }
    }

    fn stage_index(&self) -> usize {
        if self.kind.is_full_flash() {
            self.phase_index.saturating_sub(2).min(2) as usize
        } else {
            0
        }
    }

    // stdout and stderr are independent. Late markers cannot restart a pass
    // or turn off the write warning.
    fn enter(&mut self, phase: u8) -> bool {
        if phase < self.phase_index || self.round2_passed || !self.running || self.stages[2].skipped
        {
            return false;
        }
        if phase != self.phase_index {
            self.phase_index = phase;
            self.phase_started = Instant::now();
            self.is_writing_nor = phase == 3;
            self.phase_title = match phase {
                1 => "Round 1 backup",
                2 => "Building EG",
                3 => "Writing NOR",
                _ if self.kind == SappJobKind::VerifyBackup => "Compare with the camera",
                _ => "Round 2 readback",
            }
            .into();
            self.phase_detail = "Waiting for transfer data".into();
            let idx = self.stage_index();
            for (i, stage) in self.stages.iter_mut().enumerate() {
                stage.active = i == idx;
                if i < idx && !stage.skipped && !stage.done {
                    stage.finish(if i == 0 {
                        "Completed"
                    } else {
                        "Write complete"
                    });
                }
            }
            let stage = &mut self.stages[idx];
            // Build is a separate step counter after the first read. Keep
            // the read bar filled on a full flash while the image is built.
            if phase == 2 && !self.kind.is_full_flash() {
                stage.progress = 0.;
                stage.measured = false;
            } else if phase == 2 && stage.progress < 1. {
                stage.measured = false;
            }
            if !stage.measured {
                stage.detail.clone_from(&self.phase_detail);
            }
        }
        true
    }

    fn count(&mut self, phase: u8, done: u64, total: u64, unit: &str) {
        if done > total || (unit == "complete" && (done != total || total == 0)) {
            return;
        }
        if !self.enter(phase) || total == 0 {
            return;
        }
        let idx = self.stage_index();
        let stage = &mut self.stages[idx];
        if stage.done || stage.skipped || (phase == 1 && self.round1_passed) {
            return;
        }
        let fraction = (done as f64 / total as f64) as f32;
        let fraction = if done < total {
            fraction.min(1. - f32::EPSILON)
        } else {
            fraction
        };
        let target = fraction;
        let building_after_read = phase == 2 && self.kind.is_full_flash() && stage.progress == 1.;
        if !building_after_read && target < stage.progress {
            return;
        }
        let detail = match unit {
            "complete" => "Processing result".into(),
            "flash_percent" | "percent" => fill(
                if unit == "flash_percent" {
                    "Flashing NOR · {}%"
                } else {
                    "{}% of stage"
                },
                &[&format!("{:.1}", 100. * fraction)],
            ),
            // Every block is checked, written and verified: three steps.
            "block_steps" => fill(
                if done % 3 == 1 {
                    "Block {} of {} · writing"
                } else {
                    "Block {} of {} · verifying"
                },
                &[&(done / 3 + 1), &(total / 3)],
            ),
            "steps" => fill("Building EG ({}/{} steps)", &[&done, &total]),
            "bytes" => {
                let mib = done as f32 / 1048576.;
                let mut text = format!("{mib:.1}/{:.1} MiB", total as f32 / 1048576.);
                let elapsed = self.phase_started.elapsed().as_secs_f32();
                if elapsed > 0.2 {
                    text.push_str(&format!(" · {:.2} MiB/s", mib / elapsed));
                }
                text
            }
            _ => format!("{done}/{total} {}", t(unit)),
        };
        if !building_after_read {
            stage.progress = target;
            stage.measured = true;
        }
        stage.detail.clone_from(&detail);
        self.phase_detail = detail;
        if done == total {
            match phase {
                1 => self.phase_detail = "Round 1 · Checking the backup".into(),
                2 if unit == "complete" => {
                    stage.finish(if self.round1_passed {
                        "Backup verified & EG built"
                    } else {
                        "EG built (NOR read unavailable)"
                    });
                    self.phase_detail.clone_from(&stage.detail);
                }
                3 if unit == "complete" => {
                    stage.finish("Write complete");
                    self.phase_detail.clone_from(&stage.detail);
                }
                4 => self.phase_detail = "Comparing readback".into(),
                _ => {}
            }
        }
    }

    fn update_telemetry_from_line(&mut self, line: &str) {
        let line = line.strip_prefix("[stderr] ").unwrap_or(line).trim();
        if let Some(marker) = line
            .strip_prefix("[PROGRESS ")
            .and_then(|s| s.strip_suffix(']'))
        {
            let field = |prefix: &str| {
                marker
                    .split_whitespace()
                    .find_map(|s| s.strip_prefix(prefix))
            };
            let phase = match field("phase=") {
                Some("backup") => 1,
                Some("build") => 2,
                Some("write") => 3,
                Some("verify") => 4,
                _ => return,
            };
            if let (Some(done), Some(total)) = (
                field("done=").and_then(|s| s.parse().ok()),
                field("total=").and_then(|s| s.parse().ok()),
            ) {
                self.count(phase, done, total, field("detail=").unwrap_or("units"));
            }
            return;
        }
        if let Some(tty) = extract_json_str_field(line, "tty") {
            self.detected_tty = Some(tty);
        }
        if let Some(ver) = extract_json_str_field(line, "version") {
            self.detected_version = Some(ver);
        }
        if line.starts_with("[EG CHECK] ") {
            self.capture_status = Some(if line.contains("recovery=blocked") {
                "Captured EG unverified or invalid. Recovery blocked."
            } else if line.contains("trailer=erased_ffff") {
                "Known payload · erased CRC"
            } else if line.contains("trailer=stale") {
                "Known payload · stale CRC"
            } else if line.contains("trailer=mismatch") {
                "Known payload · CRC mismatch"
            } else if line.contains("identity=unknown") {
                "Valid CRC · unrecognized build"
            } else {
                "Known payload · valid CRC"
            });
        } else if line.starts_with("[VALIDATE ROUND 1 PASS]") {
            self.round1_passed = true;
            if self.enter(1) {
                self.phase_title = "Round 1 Backup Verified".into();
                let hw_anchors_ok =
                    line.ends_with("(5/5 HW anchors)") || line.ends_with("(6/6 HW anchors)");
                self.phase_detail = if hw_anchors_ok {
                    "128 MiB NOR backup & hardware anchors passed".into()
                } else {
                    "128 MiB NOR backup verified on disk (no HW anchors)".into()
                };
                self.stages[0].progress = 1.;
                self.stages[0].measured = true;
                self.stages[0].detail.clone_from(&self.phase_title);
            }
        } else if line.starts_with("[VALIDATE ROUND 2 PASS]") && self.enter(4) {
            self.round2_passed = true;
            self.files_not_saved = line.contains("no verification files were saved");
            self.phase_title = "Round 2 verification passed".into();
            self.phase_detail = "Readback matched".into();
            self.stages[2].finish("Readback matched");
            self.phase_index = 5;
        } else if line.starts_with("[WARN SAP1]")
            && line.contains("Post-write Round 2 readback skipped")
            && self.enter(4)
        {
            self.stages[2].skipped = true;
            self.stages[2].progress = 0.;
            self.stages[2].measured = false;
            self.stages[2].detail = "Skipped (device lacks nor-pull)".into();
            self.phase_detail.clone_from(&self.stages[2].detail);
        } else if line.starts_with("[WARN SAP1]")
            && line.contains("Round 1 NOR backup is unavailable")
            && self.enter(2)
        {
            if self.kind == SappJobKind::RecoverEg {
                self.stages[0].skipped = true;
                self.stages[0].detail = "Skipped (device lacks nor-pull)".into();
                self.phase_title = "Round 1 backup".into();
                self.phase_detail.clone_from(&self.stages[0].detail);
            } else {
                self.stages[0].title = "1/3 · Building EG (read unavailable)";
                if !self.stages[0].measured {
                    self.phase_detail = "NOR backup unavailable · building EG".into();
                }
            }
        } else if line.contains("[HW VERIFIED]") && line.contains("unit ") {
            if let Some((a, b)) = line.split_once(']').and_then(|(s, _)| parse_slash_pair(s)) {
                self.count(3, a, b, "units");
            }
        } else if line.starts_with("[BACKUP ") || line.starts_with("[POST-VERIFY ") {
            if let Some((a, b)) = line
                .split_once("] chunk ")
                .and_then(|(_, s)| parse_slash_pair(s))
            {
                self.count(
                    if line.starts_with("[POST-VERIFY ") {
                        4
                    } else {
                        1
                    },
                    a,
                    b,
                    "chunks",
                );
            } else if line.starts_with("[BACKUP CHECK]") {
                if self.enter(1) {
                    self.phase_title = "Compare with the camera".into();
                }
            } else if line.starts_with("[BACKUP SAP1]") {
                self.enter(1);
            }
        } else if let Some((a, b)) = line
            .strip_prefix("[CONFIRM ")
            .and_then(|s| parse_slash_pair(s.trim_end_matches(']')))
        {
            self.count(1, a, b, "chunks");
        } else if let Some(after) = line.strip_prefix("[BACKUP] Connected ") {
            if let Some((ver, _)) = after.split_once(" (") {
                self.detected_version = Some(ver.trim().into());
            }
            self.enter(1);
        } else if line.starts_with("[VALIDATE ROUND 1]") && !self.round1_passed && self.enter(1) {
            self.phase_detail = "Checking NOR and EG integrity".into();
        } else if line.starts_with("[BUILD]") || line.starts_with("[STOCK]") {
            self.enter(2);
        } else if (line.starts_with("[WRITE]") || line.starts_with("[WRITE SAP1]")) && self.enter(3)
        {
            if line.contains("Diff flashing") {
                self.stages[1].title = "2/3 · Writing only the changed blocks";
            }
            if line.contains("already matches target") {
                self.phase_detail = "Camera EG already matches target".into();
                self.stages[1].finish("Camera EG already matches target");
            }
        } else if line.starts_with("[VALIDATE ROUND 2]") {
            self.enter(4);
        } else if self.phase_index == 3
            && (line.contains("verifying input") || line.contains("\"stage\":\"verify\""))
        {
            self.phase_detail = "Verifying EG image on camera".into();
        } else if self.phase_index == 3
            && (line.contains("purging revert history") || line.contains("\"stage\":\"purge\""))
        {
            self.phase_detail = "Purging revert history".into();
        } else if line.starts_with("[SD STAGE OK]") {
            self.phase_title = "SAPPLED.BIN Staged & Verified on SD".into();
            self.phase_detail = "Insert into Zf Slot 1, hold [i]+[Delete]+[OK], power ON".into();
            self.stages[0].finish("Completed");
        }
    }

    pub fn poll(&mut self) -> Option<(SappJobKind, bool)> {
        let mut finished = None;
        while self.running {
            let ev = match self.rx.try_recv() {
                Ok(ev) => ev,
                Err(mpsc::TryRecvError::Empty) => break,
                Err(mpsc::TryRecvError::Disconnected) => SappJobEvent::Finished {
                    kind: self.kind,
                    success: false,
                    exit_code: -1,
                },
            };
            match ev {
                SappJobEvent::Checked(write) => self.checked = Some(write),
                SappJobEvent::BackedUp(info) => self.backup = Some(info),
                SappJobEvent::Probed(tty, version) => {
                    self.detected_tty = Some(tty);
                    self.detected_version = version;
                }
                SappJobEvent::Rejected(reason) => {
                    self.rejection = Some(reason);
                    self.log_lines.push(format!("ERROR: {reason}"));
                }
                SappJobEvent::Line(line) => {
                    self.update_telemetry_from_line(&line);
                    if let Some(rest) = line.strip_prefix(REST) {
                        self.rest = Some(rest.trim().into());
                    }
                    if let Some(text) = line.strip_prefix("[stderr] ") {
                        if let Some(first) = text.strip_prefix("error: ") {
                            self.error = first.into();
                        } else if !self.error.is_empty()
                            && (self.error.len() < 600 || text == NOTHING_WRITTEN || text.starts_with(ALL_WRITTEN))
                        {
                            self.error.push('\n');
                            self.error.push_str(text);
                        }
                    }
                    if let Some((_, rhs)) = line.split_once("-> ") {
                        let cand = rhs.trim();
                        if cand.contains("zf-nor-backup-") {
                            let p = PathBuf::from(cand);
                            let dir = if p
                                .extension()
                                .and_then(|e| e.to_str())
                                .is_some_and(|e| e.eq_ignore_ascii_case("bin"))
                            {
                                p.parent().map(std::path::Path::to_path_buf).unwrap_or(p)
                            } else {
                                p
                            };
                            self.session_backup_dir = Some(dir);
                        }
                    }
                    // Pure progress data only moves the bars. The log stays readable.
                    let text = line.strip_prefix("[stderr] ").unwrap_or(&line);
                    if text.starts_with("[PROGRESS ") || text.starts_with("{\"t\":\"progress\"") {
                        continue;
                    }
                    self.log_lines.push(line);
                    if self.log_lines.len() > 2500 {
                        let excess = self.log_lines.len() - 2500;
                        self.log_lines.drain(0..excess);
                    }
                }
                SappJobEvent::Finished {
                    kind,
                    success,
                    exit_code,
                } => {
                    self.running = false;
                    self.is_writing_nor = false;
                    self.last_success = Some(success);
                    self.finished_elapsed_s = Some(self.started_at.elapsed().as_secs_f32());
                    if success {
                        if !self.unconfirmed() {
                            if !kind.is_full_flash() {
                                self.stages[0].finish("Completed");
                            }
                            self.phase_index = 5;
                        }
                        if kind == SappJobKind::Probe {
                            self.phase_title = "Camera Connected & Ready".to_string();
                            self.phase_detail = format!(
                                "{} · {}",
                                self.detected_tty.as_deref().unwrap_or("USB SAPP"),
                                self.detected_version
                                    .as_deref()
                                    .unwrap_or("Nikon Zf SAPP mode")
                            );
                        } else if kind.is_full_flash() && !self.round2_passed {
                            self.phase_title = "Command finished".into();
                            self.phase_detail = "Readback unconfirmed. Review the log.".into();
                        } else if !kind.is_full_flash() && kind != SappJobKind::StageSappLed {
                            self.phase_title = "Completed".to_string();
                            self.phase_detail = self.label.clone();
                        }
                    } else {
                        self.phase_title = fill("Failed (exit {})", &[&exit_code]);
                        self.phase_detail = self
                            .rejection
                            .unwrap_or("Check transfer log below for error details")
                            .into();
                    }
                    self.log_lines.push(format!(
                        "--- {} (exit {}) ---",
                        if self.unconfirmed() {
                            "READBACK UNCONFIRMED"
                        } else if success {
                            "COMPLETED OK"
                        } else {
                            "FAILED"
                        },
                        exit_code
                    ));
                    finished = Some((kind, success));
                }
            }
        }
        finished
    }
}

#[derive(Debug, Clone)]
pub struct SappBundlePaths {
    pub python_bin: PathBuf,
    pub script_path: PathBuf,
    pub sappled_path: PathBuf,
    pub repacker_cli_path: PathBuf,
    pub sapp_cli_path: PathBuf,
    pub work_dir: PathBuf,
}

// Never pair a signed app with tools from a launcher's working directory.
fn tool_paths(exe_dir: &std::path::Path) -> Result<(PathBuf, PathBuf), String> {
    let cli_name = format!("zf-repacker{}", std::env::consts::EXE_SUFFIX);
    let cli = exe_dir.join(&cli_name);
    if exe_dir.ends_with("Contents/MacOS") {
        return Ok((exe_dir.join("../Resources/sapp"), cli));
    }
    let portable = exe_dir.join("sapp");
    if portable.is_dir() {
        return Ok((portable, cli));
    }
    // Cargo builds live in target/{debug,release}. A GUI-only debug
    // build may use its own workspace's already-built release CLI.
    let target = exe_dir
        .parent()
        .filter(|dir| dir.ends_with("target"))
        .ok_or_else(|| {
            "Expected a macOS app, portable bundle or Cargo workspace build".to_owned()
        })?;
    let root = target
        .parent()
        .ok_or_else(|| "Missing workspace directory".to_owned())?;
    let cli = if exe_dir.ends_with("debug") && !cli.is_file() {
        target.join("release").join(cli_name)
    } else {
        cli
    };
    Ok((root.join("embedded/sapp"), cli))
}

/// Resolve bundled SAPP USB tools & `zf-repacker` CLI both inside `.app` bundle and dev workspace.
pub fn locate_sapp_bundle() -> Result<SappBundlePaths, String> {
    let exe = std::env::current_exe().map_err(|e| format!("current_exe failed: {e}"))?;
    let exe_dir = exe
        .parent()
        .ok_or_else(|| "executable has no parent directory".to_string())?;

    let (sapp_dir, repacker_cli_path) = tool_paths(exe_dir)?;
    let script_path = sapp_dir.join("zf_sapp_usb.py");
    let sappled_path = sapp_dir.join("SAPPLED.BIN");
    // Always pass a bundle-local --sapp. The helper supports rev43 without
    // this optional SAP1 executable and never searches PATH with this flag.
    let sapp_cli_path = sapp_dir.join(format!("sapp{}", std::env::consts::EXE_SUFFIX));
    for path in [
        &script_path,
        &sappled_path,
        &repacker_cli_path,
        &sapp_dir.join("constants.py"),
        &sapp_dir.join("rev43_usb.py"),
        &sapp_dir.join("eg-references.json"),
    ] {
        if !path.is_file() {
            return Err(format!(
                "USB SAPP · {}: {}",
                t("Missing file"),
                path.display()
            ));
        }
    }

    let python_bin = crate::platform::python(
        &sapp_dir,
        exe_dir.ends_with("Contents/MacOS") || exe_dir.join("sapp").is_dir(),
    )?;

    Ok(SappBundlePaths {
        python_bin,
        script_path,
        sappled_path,
        repacker_cli_path,
        sapp_cli_path,
        work_dir: sapp_dir,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn packaged_tools_are_bound_to_one_bundle() {
        let bin = std::path::Path::new("/Applications/Test.app/Contents/MacOS");
        let (resources, cli) = tool_paths(bin).unwrap();
        assert_eq!(resources, bin.join("../Resources/sapp"));
        let name = format!("zf-repacker{}", std::env::consts::EXE_SUFFIX);
        assert_eq!(cli, bin.join(&name));
        let bundle = tempfile::tempdir().unwrap();
        let tools = bundle.path().join("sapp");
        fs::create_dir(&tools).unwrap();
        assert_eq!(
            tool_paths(bundle.path()).unwrap(),
            (tools, bundle.path().join(&name))
        );
        assert!(tool_paths(std::path::Path::new("/unknown/location")).is_err());
        let (resources, cli) =
            tool_paths(std::path::Path::new("/dev/project/target/release")).unwrap();
        assert_eq!(
            resources,
            std::path::Path::new("/dev/project/embedded/sapp")
        );
        assert_eq!(
            cli,
            std::path::Path::new("/dev/project/target/release").join(name)
        );
    }

    #[test]
    fn accepts_carriage_returns_crlf_and_final_fragment() {
        let mut lines = Vec::new();
        stream_lines(&b"1\r2\r\n3\n4"[..], |line| lines.push(line));
        assert_eq!(lines, ["1", "2", "3", "4"]);
    }

    #[test]
    fn successful_exit_without_readback_is_not_verified() {
        let (tx, rx) = mpsc::channel();
        let kind = SappJobKind::ApplyFlash;
        let mut job = SappBackgroundJob::new(kind, rx);
        tx.send(SappJobEvent::Finished {
            kind,
            success: true,
            exit_code: 0,
        })
        .unwrap();
        assert_eq!(job.poll(), Some((kind, true)));
        assert_eq!(job.poll(), None);
        assert!(job.unconfirmed() && job.phase_index != 5 && !job.stages[2].done);
        assert!(job.log_lines.last().unwrap().contains("UNCONFIRMED"));
    }

    /// Without the backup folder the write still passes, and the window says what is missing.
    #[test]
    fn a_check_without_saved_files_is_noticed() {
        let (_tx, rx) = mpsc::channel();
        let mut job = SappBackgroundJob::new(SappJobKind::ApplyFlash, rx);
        job.running = true;
        job.update_telemetry_from_line(
            "[VALIDATE ROUND 2 PASS] The backup folder cannot be reached, so no verification files were saved.",
        );
        assert!(job.round2_passed && job.files_not_saved);
        let helper = include_str!("../../../embedded/sapp/zf_sapp_usb.py");
        assert!(helper.contains("no verification files were saved"));
    }

    #[test]
    fn mixed_streams_keep_write_warning_and_require_verified_readback() {
        let (tx, rx) = mpsc::channel();
        let mut job = SappBackgroundJob::new(SappJobKind::ApplyFlash, rx);
        let mut previous = 0.;
        for (line, phase, measured) in [
            (
                "[PROGRESS phase=backup done=2 total=8 pct=25 detail=chunks]",
                1,
                true,
            ),
            (
                "[PROGRESS phase=build done=0 total=0 pct=0 detail=waiting]",
                2,
                false,
            ),
            (
                "[stderr] [PROGRESS phase=write done=1048576 total=2097152 pct=50 detail=bytes]",
                3,
                true,
            ),
            ("[VALIDATE ROUND 1 PASS]", 3, true),
            ("[BUILD] delayed", 3, true),
            (
                "[PROGRESS phase=write done=2 total=0 pct=0 detail=units]",
                3,
                true,
            ),
            (
                "[PROGRESS phase=verify done=3 total=8 pct=37.5 detail=chunks]",
                4,
                true,
            ),
            ("[WRITE SAP1] delayed", 4, true),
        ] {
            tx.send(SappJobEvent::Line(line.into())).unwrap();
            job.poll();
            assert_eq!(
                (
                    job.phase_index,
                    job.current_stage().measured,
                    job.is_writing_nor
                ),
                (phase, measured, phase == 3)
            );
            let progress: f32 = job.stages.iter().map(|s| s.progress).sum();
            assert!(progress >= previous && progress < 3.);
            previous = progress;
        }
        assert!(job.round1_passed && !job.round2_passed);
        job.update_telemetry_from_line("[VALIDATE ROUND 2 PASS]");
        assert!(job.round2_passed);
        assert!(!job.files_not_saved);
    }

    #[test]
    fn sap1_chunked_backup_diff_write_and_verify_advance_monotonically() {
        let (tx, rx) = mpsc::channel();
        let mut job = SappBackgroundJob::new(SappJobKind::ApplyFlash, rx);
        let mut prev = [0.; 3];
        for line in [
            "[BACKUP SAP1] Pulling 128 MiB NOR -> /tmp/zf-nor-backup-20261221/nor-full-128m.bin",
            "[stderr] [PROGRESS phase=backup done=1 total=8 pct=12.50 detail=chunks]",
            "[stderr] [PROGRESS phase=backup done=8 total=8 pct=100.00 detail=chunks]",
            "[VALIDATE ROUND 1 PASS] 128 MiB NOR",
            "[BUILD] Keyless zf-mods EG build",
            "[stderr] [PROGRESS phase=build done=1 total=1 pct=100.00 detail=complete]",
            "[WRITE SAP1] Diff flashing 3 changed 64 KiB NOR units",
            "[stderr] [PROGRESS phase=write done=1 total=3 pct=33.33 detail=units]",
            "[stderr] [PROGRESS phase=write done=3 total=3 pct=100.00 detail=units]",
            "[VALIDATE ROUND 2] Pulling full 128 MiB NOR",
            "[stderr] [PROGRESS phase=verify done=4 total=8 pct=50.00 detail=chunks]",
            "[stderr] [PROGRESS phase=verify done=8 total=8 pct=100.00 detail=chunks]",
            "[VALIDATE ROUND 2 PASS] 100% of 128 MiB NOR verified!",
        ] {
            tx.send(SappJobEvent::Line(line.into())).unwrap();
            job.poll();
            for (stage, last) in job.stages.iter().zip(&mut prev) {
                assert!(stage.progress >= *last, "pass regressed on {line}");
                *last = stage.progress;
            }
        }
        assert!(job.round1_passed && job.round2_passed);
        assert_eq!(job.current_stage().progress, 1.0);
        assert!(job
            .stages
            .iter()
            .all(|s| s.done && (s.progress - 1.0).abs() < 1e-5));
        assert_eq!(
            job.session_backup_dir.as_deref(),
            Some(std::path::Path::new("/tmp/zf-nor-backup-20261221"))
        );
    }

    #[test]
    fn readback_bytes_alone_never_confirm_a_flash() {
        for exit in [None, Some(true), Some(false)] {
            let (tx, rx) = mpsc::channel();
            let kind = SappJobKind::RecoverEg;
            let mut job = SappBackgroundJob::new(kind, rx);
            for line in [
                "[VALIDATE ROUND 2]",
                "[POST-VERIFY 128MiB] chunk 8/8",
                "[PROGRESS phase=verify done=1 total=1 detail=complete]",
            ] {
                tx.send(SappJobEvent::Line(line.into())).unwrap();
            }
            job.poll();
            assert_eq!(job.phase_detail, "Comparing readback");
            if let Some(success) = exit {
                tx.send(SappJobEvent::Finished {
                    kind,
                    success,
                    exit_code: if success { 0 } else { 1 },
                })
                .unwrap();
            }
            drop(tx);
            assert_eq!(job.poll(), Some((kind, exit.unwrap_or(false))));
            assert!(!job.running && !job.round2_passed && !job.stages[2].done);
            assert_eq!(job.unconfirmed(), exit == Some(true));
            assert_eq!(job.poll(), None);
        }
    }

    #[test]
    fn backup_and_preflight_ignore_stale_or_malformed_samples() {
        for kind in [SappJobKind::BackupOnly, SappJobKind::PreflightFlash] {
            let (_tx, rx) = mpsc::channel();
            let mut job = SappBackgroundJob::new(kind, rx);
            for line in [
                "[BACKUP 128MiB] chunk 5/8",
                "[BACKUP 128MiB] chunk 3/8",
                "[BACKUP 128MiB] chunk 12/8",
                "[PROGRESS phase=backup done=0 total=0 detail=waiting]",
                "[PROGRESS phase=verify done=2 total=0 detail=bytes]",
            ] {
                job.update_telemetry_from_line(line);
                assert_eq!(job.current_stage().progress, 0.625);
                assert!(job.current_stage().measured);
            }
            if kind == SappJobKind::PreflightFlash {
                job.update_telemetry_from_line("[VALIDATE ROUND 1 PASS]");
                job.update_telemetry_from_line(
                    "[PROGRESS phase=build done=2 total=4 detail=steps]",
                );
                assert_eq!(job.current_stage().progress, 0.5);
            }
        }
    }

    #[test]
    fn round1_backup_does_not_claim_hw_anchors_without_evidence() {
        let (_tx1, rx1) = mpsc::channel();
        let mut job_disk_only = SappBackgroundJob::new(SappJobKind::BackupOnly, rx1);
        job_disk_only.update_telemetry_from_line(
            "[VALIDATE ROUND 1 PASS] 128 MiB NOR + SNOR_USER backed up! (disk readback only; no HW anchors)",
        );
        assert!(job_disk_only.round1_passed);
        assert!(job_disk_only.phase_detail.contains("no HW anchors"));
        assert!(!job_disk_only
            .phase_detail
            .contains("hardware anchors passed"));

        let (_tx2, rx2) = mpsc::channel();
        let mut job_hw = SappBackgroundJob::new(SappJobKind::BackupOnly, rx2);
        job_hw.update_telemetry_from_line(
            "[VALIDATE ROUND 1 PASS] 128 MiB NOR + SNOR_USER backed up! (6/6 HW anchors)",
        );
        assert!(job_hw.round1_passed);
        assert!(job_hw.phase_detail.contains("hardware anchors passed"));
    }
}
