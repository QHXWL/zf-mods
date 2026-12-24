use crate::prefs::portable_path;
use crate::theme::locale::{fill, t};
use std::path::Path;
use crate::platform;

use eframe::egui::{self, RichText, Ui};
use zf_repacker_core::classify::DetectedFileKind;

use crate::app::{KeyEntryMode, KeyValidationUiState, ProbeSlot, RepackerApp, ShaCheck};
use crate::theme::{self, StatusTone};
use crate::widgets;
use zf_repacker_core::crypto::is_valid_hex_len;
use zf_repacker_core::modlib::{AF_BANK_ID, BASE_BANK_ID};

/// Each row gets the full width, including inside the inspector.
pub fn render_active_bank_chips(app: &RepackerApp, ui: &mut Ui) {
    ui.scope(|ui| {
        ui.spacing_mut().item_spacing.y = 4.0;
        ui.spacing_mut().interact_size.y = 16.;
        for bank in &app.lib_info.banks {
            let is_base = bank.required || bank.id == BASE_BANK_ID;
            let active = is_base || app.selected_optional_banks.contains(&bank.id);
            let (short_name, tone) = match bank.id.as_str() {
                BASE_BANK_ID => (t("Essentials + Fenestra"), StatusTone::Locked),
                "photo-shooting" => (t("Photo & Stills"), StatusTone::Pass),
                "video-log" => (t("Video & Log"), StatusTone::Locked),
                "focus-lens" => (t("Focus Assist"), StatusTone::Pass),
                "controls-picctrl" => (t("Controls & PicCtrl"), StatusTone::Locked),
                "shutter-shield" => (t("Shutter Shield"), StatusTone::Warn),
                "focus-spoof" => (t("LV 60 Hz & Z8 ID"), StatusTone::Pass),
                "qwerty-keyboard" => (t("QWERTY Keyboard"), StatusTone::Pass),
                AF_BANK_ID => continue,
                _ => (bank.name.as_str(), StatusTone::Neutral),
            };
            crate::motion::reveal(
                ui,
                ui.id().with(("summary", &bank.id)),
                active,
                crate::motion::CARD,
                |ui| {
                    ui.horizontal(|ui| {
                        let (r, _) =
                            ui.allocate_exact_size(egui::vec2(10., 16.), egui::Sense::hover());
                        ui.painter().circle_filled(r.center(), 3., tone.fg());
                        ui.add(
                            egui::Label::new(RichText::new(short_name).font(theme::font_body_sm()))
                                .extend(),
                        );
                    });
                },
            );
        }
        crate::motion::reveal(
            ui,
            ui.id().with("wifi_summary"),
            app.wifi_region_on,
            crate::motion::CARD,
            |ui| {
                ui.horizontal(|ui| {
                    let (r, _) = ui.allocate_exact_size(egui::vec2(10., 16.), egui::Sense::hover());
                    ui.painter().circle_filled(r.center(), 3., StatusTone::Warn.fg());
                    let text = fill("Wi-Fi region {}", &[&app.wifi_region]);
                    ui.add(egui::Label::new(RichText::new(text).font(theme::font_body_sm())).extend());
                });
            },
        );
    });
}

pub fn copy_text(ctx: &egui::Context, text: &str) {
    ctx.copy_text(text.to_string());
}

pub fn short_display_path(raw: &str) -> String {
    let display = portable_path(Path::new(raw.trim()));
    let trimmed = display.as_str();
    if trimmed.is_empty() {
        return String::new();
    }
    let p = Path::new(trimmed);
    let fname = p
        .file_name()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_else(|| trimmed.to_string());
    if let Some(parent) = p.parent().and_then(|pr| pr.file_name()) {
        format!("{}/{}", parent.to_string_lossy(), fname)
    } else {
        fname
    }
}

/// Essential single-row Stock Firmware (`Z_f_0301.bin`) selector with automatic wrong-slot fix.
pub fn render_simple_stock_row(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    let ready = app.is_stock_ready();
    ui.horizontal_wrapped(|ui| {
        ui.label(
            RichText::new(t("STOCK FIRMWARE"))
                .font(theme::font_mono_sm())
                .strong()
                .color(theme::engrave()),
        );

        if app.stock.probing {
            widgets::status_pill(ui, t("VERIFYING..."), StatusTone::Neutral);
        } else if ready {
            widgets::status_pill(ui, t("OFFICIAL C 3.01 OK"), StatusTone::Pass);
            ui.label(
                RichText::new(short_display_path(&app.stock.path))
                    .font(theme::font_mono_sm())
                    .color(theme::graphite()),
            )
            .on_hover_text(portable_path(Path::new(app.stock.path.trim())));
        } else if app.stock.path.trim().is_empty() {
            ui.label(
                RichText::new(t("Drop or select official Nikon Z_f_0301.bin"))
                    .font(theme::font_body_sm())
                    .color(theme::graphite()),
            );
        } else {
            widgets::status_pill(ui, t("CHECK FILE"), StatusTone::Warn);
            ui.label(
                RichText::new(short_display_path(&app.stock.path))
                    .font(theme::font_mono_sm())
                    .color(theme::verify_warn()),
            );
        }

        {
            if !app.stock.path.trim().is_empty()
                && widgets::chip_button(ui, t("Clear"), false).clicked()
            {
                app.clear_slot(ProbeSlot::Stock);
            }
            if widgets::secondary_button(
                ui,
                if ready {
                    t("Change Stock FW...")
                } else {
                    t("Select Stock FW...")
                },
                true,
            )
            .clicked()
            {
                if let Some(p) = rfd::FileDialog::new()
                    .set_title(t("Select official Nikon Z_f_0301.bin"))
                    .add_filter(t("Nikon Firmware"), &["bin", "BIN"])
                    .pick_file()
                {
                    app.stock.path = p.display().to_string();
                    app.trigger_classify_slot(ctx, ProbeSlot::Stock);
                }
            }
        }
    });

    // Helpful 1-click auto-fix if user accidentally picked an EG or Key file here
    if !ready && !app.stock.probing {
        if let Some(cls) = &app.stock.class {
            match &cls.kind {
                DetectedFileKind::CandidateEg { .. } => {
                    ui.label(
                        RichText::new(
                            t("That is a raw .eg.bin image — please select the official Nikon Z_f_0301.bin package."),
                        )
                        .font(theme::font_body_sm())
                        .color(theme::verify_warn()),
                    );
                }
                DetectedFileKind::KeyJson => {
                    ui.horizontal_wrapped(|ui| {
                        ui.label(
                            RichText::new(t("That is a key JSON file, not stock Z_f_0301.bin."))
                                .font(theme::font_body_sm())
                                .color(theme::verify_warn()),
                        );
                        if widgets::chip_button(ui, t("Use as Key File ->"), false).clicked() {
                            app.use_stock_as_key_file(ctx);
                        }
                    });
                }
                DetectedFileKind::CustomPackage { .. } => {
                    ui.label(
                        RichText::new(
                            t("This Z_f_0301.bin is already modified — please select the untouched official Nikon C 3.01 Z_f_0301.bin."),
                        )
                        .font(theme::font_body_sm())
                        .color(theme::verify_warn()),
                    );
                }
                _ if !app.stock.path.trim().is_empty() => {
                    ui.label(
                        RichText::new(&cls.summary)
                            .font(theme::font_body_sm())
                            .color(theme::verify_warn()),
                    );
                }
                _ => {}
            }
        }
    }
}

/// Key File & Manual Hex Input section (mandatory for all SD-card firmware mod builds).
/// Supports Key JSON file path, Stream + K8 file paths, or direct in-memory AES-256 / CTR IV / K8 hex input boxes
/// with live zero-secret cryptographic `Validate Key` (`KEY PASS` / `KEY FAIL`).
pub fn render_simple_key_row(
    app: &mut RepackerApp,
    ctx: &egui::Context,
    ui: &mut Ui,
    reason_when_required: Option<&str>,
) {
    let keys_ready = app.is_keys_ready();
    let stock_ready = app.is_stock_ready();
    let validating = matches!(app.key_validation, KeyValidationUiState::Running);

    ui.horizontal_wrapped(|ui| {
        ui.label(
            RichText::new(t("KEY FILE"))
                .font(theme::font_mono_sm())
                .strong()
                .color(theme::engrave()),
        );

        if app.key_json.probing || app.stream.probing || app.k8.probing || validating {
            widgets::status_pill(ui, t("CHECKING..."), StatusTone::Neutral);
        } else if let KeyValidationUiState::Done(Ok(ref rep)) = app.key_validation {
            if rep.passed {
                widgets::status_pill(ui, "KEY PASS", StatusTone::Pass);
            } else {
                widgets::status_pill(ui, "KEY FAIL", StatusTone::Fail);
            }
        } else if matches!(app.key_validation, KeyValidationUiState::Done(Err(_))) {
            widgets::status_pill(ui, "KEY FAIL", StatusTone::Fail);
        } else if keys_ready {
            widgets::status_pill(ui, t("KEY FOUND, NOT CHECKED"), StatusTone::Neutral);
            ui.label(
                RichText::new(app.active_key_summary())
                    .font(theme::font_mono_sm())
                    .color(theme::graphite()),
            );
        } else {
            widgets::status_pill(ui, t("REQUIRED"), StatusTone::Warn);
        }

        if widgets::chip_button(
            ui,
            t("Key JSON"),
            app.key_entry_mode == KeyEntryMode::KeyJsonFile,
        )
        .clicked()
        {
            app.set_key_entry_mode(KeyEntryMode::KeyJsonFile);
        }
        if widgets::chip_button(
            ui,
            t("Stream + K8"),
            app.key_entry_mode == KeyEntryMode::StreamAndK8Files,
        )
        .clicked()
        {
            app.set_key_entry_mode(KeyEntryMode::StreamAndK8Files);
        }
        if widgets::chip_button(
            ui,
            t("Manual Hex"),
            app.key_entry_mode == KeyEntryMode::ManualHex,
        )
        .clicked()
        {
            app.set_key_entry_mode(KeyEntryMode::ManualHex);
        }

        let can_validate = keys_ready && stock_ready && !validating;
        if widgets::secondary_button(ui, t("Validate Key"), can_validate).clicked() {
            app.start_key_validation(ctx);
        }
        let has_any = !app.key_json.path.trim().is_empty()
            || !app.stream.path.trim().is_empty()
            || !app.k8.path.trim().is_empty()
            || !app.manual_aes_key.is_empty()
            || !app.manual_ctr_iv.is_empty()
            || !app.manual_k8_hex.is_empty();
        if has_any && widgets::chip_button(ui, t("Clear"), false).clicked() {
            app.clear_key_inputs();
        }
    });

    if !keys_ready {
        let hint = reason_when_required
            .map(|r| fill("Required for {} (zf-c301-key.json or stream + k8)", &[&r]))
            .unwrap_or_else(|| t("Required: select zf-c301-key.json (or stream + k8)").into());
        ui.label(
            RichText::new(hint)
                .font(theme::font_body_sm())
                .color(theme::graphite()),
        );
    }

    ui.add_space(4.0);
    match app.key_entry_mode {
        KeyEntryMode::KeyJsonFile => {
            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(t("KEY JSON"))
                        .font(theme::font_mono_sm())
                        .color(theme::graphite()),
                );
                let resp = ui.add(
                    egui::TextEdit::singleline(&mut app.key_json.path).id_salt("key_json_path")
                        .font(theme::font_mono_sm())
                        .desired_width((ui.available_width() - 128.0).max(160.0))
                        .hint_text(t("Path to zf-c301-key.json")),
                );
                if resp.changed() {
                    app.invalidate_key_validation();
                }
                if (resp.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter)))
                    || resp.lost_focus()
                {
                    app.trigger_classify_slot(ctx, ProbeSlot::KeyJson);
                }
                if widgets::secondary_button(ui, t("Select Key..."), true).clicked() {
                    if let Some(p) = rfd::FileDialog::new()
                        .set_title(t(
                            "Select zf-c301-key.json (or zf-body-stream.bin / zf-digest-suffix.bin)",
                        ))
                        .pick_file()
                    {
                        app.assign_key_file_auto(ctx, p);
                    }
                }
            });
            if !app.key_json.probing && !app.key_json.path.trim().is_empty() {
                if let Some(cls) = &app.key_json.class {
                    if !matches!(cls.kind, DetectedFileKind::KeyJson) {
                        ui.label(
                            RichText::new(&cls.summary)
                                .font(theme::font_body_sm())
                                .color(theme::verify_warn()),
                        );
                    }
                }
            }
        }
        KeyEntryMode::StreamAndK8Files => {
            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(t("XOR STREAM"))
                        .font(theme::font_mono_sm())
                        .color(theme::graphite()),
                );
                let resp = ui.add(
                    egui::TextEdit::singleline(&mut app.stream.path).id_salt("stream_path")
                        .font(theme::font_mono_sm())
                        .desired_width((ui.available_width() - 128.0).max(160.0))
                        .hint_text(t("Path to zf-body-stream.bin (107,819,653 B)")),
                );
                if resp.changed() {
                    app.invalidate_key_validation();
                }
                if resp.lost_focus() {
                    app.trigger_classify_slot(ctx, ProbeSlot::Stream);
                }
                if widgets::secondary_button(ui, t("Browse..."), true).clicked() {
                    if let Some(p) = rfd::FileDialog::new()
                        .set_title(t("Select zf-body-stream.bin"))
                        .pick_file()
                    {
                        app.assign_key_file_auto(ctx, p);
                    }
                }
            });
            ui.add_space(2.0);
            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(t("K8 SUFFIX"))
                        .font(theme::font_mono_sm())
                        .color(theme::graphite()),
                );
                let resp = ui.add(
                    egui::TextEdit::singleline(&mut app.k8.path).id_salt("k8_path")
                        .font(theme::font_mono_sm())
                        .desired_width((ui.available_width() - 128.0).max(160.0))
                        .hint_text(t("Path to zf-digest-suffix.bin (8 B)")),
                );
                if resp.changed() {
                    app.invalidate_key_validation();
                }
                if resp.lost_focus() {
                    app.trigger_classify_slot(ctx, ProbeSlot::K8);
                }
                if widgets::secondary_button(ui, t("Browse..."), true).clicked() {
                    if let Some(p) = rfd::FileDialog::new()
                        .set_title(t("Select zf-digest-suffix.bin"))
                        .pick_file()
                    {
                        app.assign_key_file_auto(ctx, p);
                    }
                }
            });
        }
        KeyEntryMode::ManualHex => {
            let masked = !app.manual_keys_visible;
            let aes_ok = is_valid_hex_len(&app.manual_aes_key, 32);
            let iv_ok = is_valid_hex_len(&app.manual_ctr_iv, 16);
            let k8_ok = is_valid_hex_len(&app.manual_k8_hex, 8);

            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(t("AES-256 KEY"))
                        .font(theme::font_mono_sm())
                        .color(theme::graphite()),
                );
                let resp = ui.add(
                    egui::TextEdit::singleline(&mut app.manual_aes_key).id_salt("manual_aes_key")
                        .password(masked)
                        .font(theme::font_mono_sm())
                        .desired_width((ui.available_width() - 96.0).max(160.0))
                        .hint_text(t("64 hex characters (32 bytes)")),
                );
                if resp.changed() {
                    app.invalidate_key_validation();
                }
                let n = app.manual_aes_key.trim().len();
                ui.label(
                    RichText::new(if aes_ok {
                        "64/64 OK".to_string()
                    } else {
                        format!("{n}/64")
                    })
                    .font(theme::font_mono_sm())
                    .color(if aes_ok {
                        theme::verify_pass()
                    } else {
                        theme::graphite()
                    }),
                );
            });
            ui.add_space(2.0);
            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(t("CTR IV"))
                        .font(theme::font_mono_sm())
                        .color(theme::graphite()),
                );
                let resp = ui.add(
                    egui::TextEdit::singleline(&mut app.manual_ctr_iv).id_salt("manual_ctr_iv")
                        .password(masked)
                        .font(theme::font_mono_sm())
                        .desired_width((ui.available_width() - 96.0).max(160.0))
                        .hint_text(t("32 hex characters (16 bytes)")),
                );
                if resp.changed() {
                    app.invalidate_key_validation();
                }
                let n = app.manual_ctr_iv.trim().len();
                ui.label(
                    RichText::new(if iv_ok {
                        "32/32 OK".to_string()
                    } else {
                        format!("{n}/32")
                    })
                    .font(theme::font_mono_sm())
                    .color(if iv_ok {
                        theme::verify_pass()
                    } else {
                        theme::graphite()
                    }),
                );
            });
            ui.add_space(2.0);
            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(t("K8 SUFFIX"))
                        .font(theme::font_mono_sm())
                        .color(theme::graphite()),
                );
                let resp = ui.add(
                    egui::TextEdit::singleline(&mut app.manual_k8_hex).id_salt("manual_k8_hex")
                        .password(masked)
                        .font(theme::font_mono_sm())
                        .desired_width((ui.available_width() - 168.0).max(140.0))
                        .hint_text(t("16 hex characters (8 bytes)")),
                );
                if resp.changed() {
                    app.invalidate_key_validation();
                }
                let n = app.manual_k8_hex.trim().len();
                ui.label(
                    RichText::new(if k8_ok {
                        "16/16 OK".to_string()
                    } else {
                        format!("{n}/16")
                    })
                    .font(theme::font_mono_sm())
                    .color(if k8_ok {
                        theme::verify_pass()
                    } else {
                        theme::graphite()
                    }),
                );
                if widgets::chip_button(
                    ui,
                    if app.manual_keys_visible {
                        t("Hide")
                    } else {
                        t("Show")
                    },
                    app.manual_keys_visible,
                )
                .clicked()
                {
                    app.manual_keys_visible = !app.manual_keys_visible;
                }
            });
            ui.label(
                RichText::new(t("In-memory only: never saved to disk or written to logs."))
                    .font(theme::font_body_sm())
                    .color(theme::graphite()),
            );
        }
    }

    match &app.key_validation {
        KeyValidationUiState::Done(Ok(rep)) => {
            ui.add_space(4.0);
            if rep.passed {
                ui.label(
                    RichText::new(t(
                        "KEY PASS: All key components verified against stock Z_f_0301.bin.",
                    ))
                    .font(theme::font_body_sm())
                    .color(theme::verify_pass()),
                );
            } else {
                ui.label(
                    RichText::new(t(
                        "KEY FAIL: One or more keys failed verification against stock Z_f_0301.bin.",
                    ))
                    .font(theme::font_body_sm())
                    .color(theme::verify_fail()),
                );
                for chk in &rep.checks {
                    if !chk.passed {
                        ui.label(
                            RichText::new(format!("• {}: {}", chk.key_name, chk.detail))
                                .font(theme::font_mono_sm())
                                .color(theme::verify_fail()),
                        );
                    }
                }
            }
        }
        KeyValidationUiState::Done(Err(err)) => {
            ui.add_space(4.0);
            ui.label(
                RichText::new(format!("KEY FAIL: {err}"))
                    .font(theme::font_body_sm())
                    .color(theme::verify_fail()),
            );
        }
        _ => {}
    }
}

pub fn render_build_result(app: &mut RepackerApp, ui: &mut Ui) {
    let custom = app.build_fw_custom_eg;
    let build = if custom {
        &app.eg_build
    } else {
        &app.mod_build
    };
    if let Some(result) = &build.result {
        widgets::flat_panel(ui, |ui| {
            let ink = crate::motion::arrival(ui, ui.id().with("receipt"), crate::motion::CARD);
            ui.multiply_opacity(0.8 + 0.2 * ink);
            if let Err(err) = result {
                widgets::section_header(
                    ui,
                    "",
                    if custom {
                        t("REPACK ERROR")
                    } else {
                        t("BUILD ERROR")
                    },
                    Some((t("[FAIL]"), StatusTone::Fail)),
                );
                ui.label(
                    RichText::new(t(err))
                        .font(theme::font_body_sm())
                        .color(theme::verify_fail()),
                );
            }

            if let Ok(receipt) = result {
                let (version, path, hash) = (&receipt.version, &receipt.path, &receipt.hash);
                widgets::section_header(
                    ui,
                    "",
                    &fill("UPDATABLE Z_f_0301.bin READY ({})", &[&version]),
                    Some((
                        if custom {
                            t("[PASS] VERIFIED")
                        } else {
                            t("[PASS] SHA-256 & BYTES VERIFIED")
                        },
                        StatusTone::Pass,
                    )),
                );

                widgets::kv_row(ui, t("FILE"), &portable_path(path), theme::engrave());
                widgets::kv_row(ui, "SHA-256", hash, theme::verify_pass());

                if let Some(Ok(deployed_path)) = &receipt.stage {
                    widgets::hairline_sep(ui);
                    ui.label(
                        RichText::new(fill("Copied & verified on SD card: {}  —  Eject card, unplug USB cable from camera, and open Setup -> Firmware version -> Update.", &[&portable_path(deployed_path)]))
                        .font(theme::font_body_sm())
                        .color(theme::verify_pass()),
                    );
                }
                if let Some(Err(sd_err)) = &receipt.stage {
                    widgets::hairline_sep(ui);
                    ui.label(
                        RichText::new(fill("SD Copy Error: {}", &[&sd_err]))
                            .font(theme::font_body_sm())
                            .color(theme::verify_fail()),
                    );
                }

                ui.add_space(6.0);
                ui.horizontal_wrapped(|ui| {
                    if widgets::secondary_button(ui, t(platform::REVEAL_LABEL), true).clicked() {
                        platform::reveal(path);
                    }
                    if widgets::secondary_button(ui, t("Copy SHA-256"), true).clicked() {
                        copy_text(ui.ctx(), hash);
                        app.status_hint =
                            Some((true, t("Copied Z_f_0301.bin SHA-256 to clipboard.").into()));
                    }
                });
            }
        });
        ui.add_space(10.0);
    }
}

pub fn render_build_destination(app: &mut RepackerApp, ui: &mut Ui) {
    // Locked `03.01.` + `01..=99` Patch Version Selector
    ui.horizontal_wrapped(|ui| {
        ui.label(
            RichText::new(t("UPDATE VERSION"))
                .font(theme::font_mono_sm())
                .strong()
                .color(theme::engrave()),
        );
        let mut patch = app.patch_num();
        if widgets::locked_patch_selector(ui, &mut patch) {
            app.set_patch_num(patch);
        }
    });

    widgets::hairline_sep(ui);
    render_output_location_row(app, ui);

    widgets::hairline_sep(ui);
    render_sd_card_selector_row(app, ui);
}

/// Compact output parent folder row (builds automatically create a fresh timestamped folder inside).
fn render_output_location_row(app: &mut RepackerApp, ui: &mut Ui) {
    let parent = app.resolved_output_parent();
    ui.horizontal_wrapped(|ui| {
        ui.label(
            RichText::new(t("SAVE TO"))
                .font(theme::font_mono_sm())
                .strong()
                .color(theme::engrave()),
        );
        ui.label(
            RichText::new(fill(
                "{} (creates fresh build folder automatically)",
                &[&portable_path(&parent)],
            ))
            .font(theme::font_mono_sm())
            .color(theme::graphite()),
        );
        {
            if widgets::secondary_button(ui, t("Change Folder..."), true).clicked() {
                if let Some(dir) = rfd::FileDialog::new()
                    .set_title(t("Choose one folder for all files"))
                    .pick_folder()
                {
                    app.set_backup_folder(&dir);
                }
            }
        }
    });
}

/// Nothing is selected by itself. Every choice is confirmed in `drive_dialog`.
fn render_sd_card_selector_row(app: &mut RepackerApp, ui: &mut Ui) {
    ui.horizontal_wrapped(|ui| {
        ui.label(
            RichText::new(t("SD CARD TARGET"))
                .font(theme::font_mono_sm())
                .strong()
                .color(theme::engrave()),
        );

        if let Some(vol) = app.selected_sd_volume() {
            let tone = if vol.drive_type.is_sd_card() {
                StatusTone::Pass
            } else {
                StatusTone::Warn
            };
            widgets::status_pill(ui, t(vol.drive_type.badge()), tone);
        } else {
            widgets::status_pill(ui, t("Disk only"), StatusTone::Neutral);
        }

        sd_target_picker(app, ui);
        if widgets::chip_button(ui, t("Refresh Drives"), false).clicked() {
            app.refresh_sd_volumes();
        }
    });
}

pub fn sd_target_picker(app: &mut RepackerApp, ui: &mut Ui) {
    let label = app
        .selected_sd_volume()
        .map(|v| v.selector_label(t(v.drive_type.badge())))
        .unwrap_or_else(|| t("Save to disk only").to_string());
    // ComboBox::width is a minimum. Reserve the whole field in the wrapping
    // parent first, then constrain the text and arrow to that same rectangle.
    let width = ui.max_rect().width().min(300.);
    ui.allocate_ui_with_layout(
        egui::vec2(width, theme::CHIP_HEIGHT),
        egui::Layout::top_down(egui::Align::Min),
        |ui| {
            let picker = egui::ComboBox::from_id_salt("sd_target")
                .width(width)
                .truncate()
                .selected_text(
                    RichText::new(&label)
                        .font(theme::font_body_sm())
                        .color(theme::engrave()),
                )
                .show_ui(ui, |ui| {
                    widgets::popup(ui);
                    let row = ui.selectable_label(
                        app.mod_stage_sd_target.is_empty(),
                        t("None (Save to disk only)"),
                    );
                    widgets::feedback(ui, &row);
                    if row.clicked() {
                        app.mod_stage_sd_target.clear();
                        // Also for a choice by keyboard or VoiceOver, which is no mouse click.
                        ui.memory_mut(|m| m.close_popup());
                    }
                    if drive_choices(app, ui, false) {
                        ui.memory_mut(|m| m.close_popup());
                    }
                });
            widgets::feedback(ui, &picker.response);
            picker.response.on_hover_text(label);
        },
    );
}

/// The USB panel and the build picker share the same grouping and warnings.
/// `unreadable` also lists cards that must be formatted before anything else.
pub fn drive_choices(app: &mut RepackerApp, ui: &mut Ui, unreadable: bool) -> bool {
    let volumes: Vec<_> = app
        .detected_volumes
        .iter()
        .filter(|v| unreadable || v.readable())
        .collect();
    let mut choice = None;
    let others = volumes
        .iter()
        .filter(|v| !v.drive_type.is_sd_card())
        .count();
    let mut list = |ui: &mut Ui, sd_only: bool| {
        for vol in volumes
            .iter()
            .filter(|v| v.drive_type.is_sd_card() == sd_only)
        {
            let sd = vol.drive_type.is_sd_card();
            // Keep a drive's clickable name alongside its badge, even in a narrow popup.
            ui.horizontal(|ui| {
                ui.style_mut().wrap_mode = Some(egui::TextWrapMode::Truncate);
                widgets::status_pill(
                    ui,
                    t(vol.drive_type.badge()),
                    if sd {
                        StatusTone::Pass
                    } else {
                        StatusTone::Warn
                    },
                );
                let label = RichText::new(format!("{} · {}", vol.name, vol.capacity_display))
                    .color(if sd {
                        theme::engrave()
                    } else {
                        theme::graphite()
                    });
                let row = ui
                    .selectable_label(
                        vol.path == std::path::Path::new(&app.mod_stage_sd_target),
                        label,
                    )
                    .on_hover_text(vol.selector_label(t(vol.drive_type.badge())));
                widgets::feedback(ui, &row);
                if row.clicked() {
                    choice = Some(vol.path.clone());
                }
            });
        }
    };
    list(ui, true);
    if others > 0 {
        widgets::disclosure(
            ui,
            "other_drives",
            &fill("Other drives, not SD cards ({})", &[&others]),
            |ui| list(ui, false),
        );
    }
    if let Some(path) = choice {
        app.ask_drive(&path);
        true
    } else {
        false
    }
}

/// The second caution. Only this dialog makes a drive the target.
pub fn drive_dialog(app: &mut RepackerApp, ctx: &egui::Context) {
    let Some(vol) = app.drive_ask.clone() else {
        return;
    };
    let (mut yes, mut back) = (false, false);
    let modal = widgets::dialog(ctx, egui::Id::new("drive_dialog"), 560., |ui| {
        ui.label(
            RichText::new(t("Is this the right drive?"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        ui.add(
            egui::Label::new(
                RichText::new(format!("{} · {}", vol.name, vol.capacity_display))
                    .font(theme::font_title()),
            )
            .wrap(),
        );
        ui.add(
            egui::Label::new(
                RichText::new(format!(
                    "{} · {} · {}",
                    t(vol.drive_type.badge()),
                    vol.drive_name,
                    vol.path.display()
                ))
                .font(theme::font_body_sm())
                .color(theme::graphite()),
            )
            .wrap(),
        );
        let mut texts = vec![t(
            "Caution: the next steps can erase this drive or change files on it. Check the name and the size.",
        )
        .to_owned()];
        if !vol.drive_type.is_sd_card() {
            texts.push(t("The computer does not report this drive as an SD card. It could be a hard drive with your files. A card in a USB reader can also look like this.").into());
        }
        widgets::amber_box(ui, &texts);
        ui.horizontal_wrapped(|ui| {
            back = widgets::outline_cta(ui, t("Go back"), true).clicked();
            yes = widgets::primary_shutter_cta(ui, t("Yes, use this drive"), true).clicked();
        });
    });
    if yes {
        app.confirm_drive();
    } else if back || modal.should_close() {
        app.drive_ask = None;
    }
}

/// Tools menu: choose a card, then the regular format warnings follow.
pub fn gpt_dialog(app: &mut RepackerApp, ctx: &egui::Context) {
    use zf_repacker_core::sd::CardFormat;
    let working = app.card_format.is_some();
    let (mut next, mut cancel, mut refresh) = (false, false, false);
    // The next window explains it if the app cannot format this kind of drive.
    let card = app.selected_sd_volume().map(|v| v.path.clone());
    let modal = widgets::dialog(ctx, egui::Id::new("gpt_dialog"), 560., |ui| {
        ui.label(
            RichText::new(t("Format a card back to GPT"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        ui.add(egui::Label::new(t("SAPP does not work from a GPT card.")).wrap());
        if working {
            ui.horizontal(|ui| {
                ui.spinner();
                ui.label(t("Formatting the card. Do not remove it."));
            });
            return;
        }
        widgets::amber_box(
            ui,
            &[t("Formatting deletes every photo and video on this card. The camera itself is not changed.").into()],
        );
        ui.label(RichText::new(t("Choose the card:")).font(theme::font_title()));
        if app.detected_volumes.is_empty() {
            ui.label(t("No drive found. Insert the card, then choose Refresh Drives."));
        }
        drive_choices(app, ui, true);
        ui.horizontal_wrapped(|ui| {
            cancel = widgets::outline_cta(ui, t("Cancel"), true).clicked();
            refresh = widgets::outline_cta(ui, t("Refresh Drives"), true).clicked();
            next = widgets::primary_shutter_cta(ui, t("Continue"), card.is_some()).clicked();
        });
    });
    if refresh {
        app.refresh_sd_volumes();
    } else if let (true, Some(path)) = (next, card) {
        app.check_selected_card();
        app.open_review(crate::sapp_guard::Review::Format(path, CardFormat::Gpt));
    } else if (cancel || modal.should_close()) && !working {
        app.gpt_open = false;
    }
}

/// What is known about a SHA-256: the saved list beside the file, or Nikon's files.
fn known_file(path: &std::path::Path, hash: &str) -> Option<(bool, String)> {
    use zf_repacker_core::constants::{STOCK_EG_PAYLOAD_SHA256, STOCK_EG_SHA256};
    if hash == STOCK_EG_SHA256 || hash == STOCK_EG_PAYLOAD_SHA256 {
        return Some((true, t("This is Nikon's original C 3.01 firmware (EG).").into()));
    }
    if hash == zf_repacker_core::constants::STOCK_PACKAGE_SHA256 {
        return Some((true, t("This is Nikon's original update file Z_f_0301.bin.").into()));
    }
    if let Some(entry) = crate::sapp_guard::manifest_entry(path) {
        return Some(if entry.sha256.eq_ignore_ascii_case(hash) {
            let what = format!("{} · {}", t(&entry.area), t(&entry.purpose));
            (true, format!("{} {what}", t("It matches SHA256.json in the same folder.")))
        } else {
            (false, t("It does NOT match SHA256.json in the same folder. Do not use this file.").into())
        });
    }
    let list = std::fs::read_to_string(path.with_file_name("SHA256SUMS.txt")).ok()?;
    let name = path.file_name()?.to_str()?;
    let (saved, _) = list
        .lines()
        .filter_map(|l| l.split_once("  "))
        .find(|(_, n)| n.trim() == name)?;
    Some(if saved.eq_ignore_ascii_case(hash) {
        (true, t("It matches SHA256SUMS.txt in the same folder.").into())
    } else {
        (false, t("It does NOT match SHA256SUMS.txt in the same folder. Do not use this file.").into())
    })
}

/// Optional tool. It reads one file and changes nothing.
pub fn sha_dialog(app: &mut RepackerApp, ctx: &egui::Context) {
    let mut close = false;
    let modal = widgets::dialog(ctx, egui::Id::new("sha_dialog"), 600., |ui| {
        let Some(check) = &mut app.sha_check else {
            return;
        };
        ui.label(
            RichText::new(t("Check a file (SHA-256)"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        ui.label(t("Two files with the same SHA-256 are identical. This check is optional."));
        if let Some(result) = &check.result {
            ui.add(egui::Label::new(crate::prefs::portable_path(&check.path)).wrap());
            match result {
                Ok(hash) => {
                    ui.add(
                        egui::Label::new(RichText::new(hash).font(theme::font_mono_sm())).wrap(),
                    );
                    if let Some((good, text)) = known_file(&check.path, hash) {
                        ui.colored_label(
                            if good { theme::verify_pass() } else { theme::verify_fail() },
                            text,
                        );
                    }
                    let wanted = check.expected.trim();
                    if !wanted.is_empty() {
                        if wanted.len() < 64 {
                            ui.label(t("A SHA-256 has 64 characters. Paste or type all of them."));
                        } else if wanted.eq_ignore_ascii_case(hash) {
                            ui.colored_label(theme::verify_pass(), t("Match. The file is identical."));
                        } else {
                            ui.colored_label(
                                theme::verify_fail(),
                                t("No match. This is a different or a damaged file."),
                            );
                        }
                    }
                }
                Err(error) => {
                    ui.colored_label(theme::verify_fail(), error);
                }
            }
        }
        ui.label(t("Expected SHA-256 (optional)"));
        ui.add(
            egui::TextEdit::singleline(&mut check.expected).id_salt("expected_sha")
                .margin(egui::Margin::symmetric(10, 9))
                .desired_width(ui.available_width() - 20.)
                .font(theme::font_mono_sm()),
        );
        ui.horizontal_wrapped(|ui| {
            close = widgets::outline_cta(ui, t("Close"), true).clicked();
            if widgets::primary_shutter_cta(ui, t("Choose a file…"), true).clicked() {
                if let Some(path) = rfd::FileDialog::new().pick_file() {
                    let expected = std::mem::take(&mut check.expected);
                    *check = ShaCheck {
                        expected,
                        ..ShaCheck::of(&path)
                    };
                }
            }
        });
    });
    if close || modal.should_close() {
        app.sha_check = None;
    }
}

pub const DISCLAIMER: [&str; 9] = [
    "This mod is highly risky. It can potentially brick your camera, void its warranty and erase your data.",
    "You proceed at your own risk. The author is not responsible for anything that happens.",
    "Support is not available for this project. The author does not offer any support for a bricked or damaged camera, in any way, shape or form.",
    "This project is 100% AI-generated and might contain errors. The tests do not prove that a mod is safe.",
    "You must know what you are doing. Do your own research first, or use AI agents to help you understand how this mod works.",
    "No instructions are completely foolproof, and these are not either.",
    "The author will not provide any decrypted Nikon code or any key.",
    "If you download, build, install or use anything from this project, or do anything else with it, you agree to all of this.",
    "Provided as is, without any warranty. Not affiliated with Nikon.",
];

/// Closing while the app is busy asks twice.
pub fn close_dialog(app: &mut RepackerApp, ctx: &egui::Context) {
    let last = app.close_ask == Some(true);
    let writing = app
        .sapp_job
        .as_ref()
        .is_some_and(|j| j.running && j.kind.is_full_flash());
    let (mut stay, mut go) = (false, false);
    let modal = widgets::dialog(ctx, egui::Id::new(("close_dialog", last)), 600., |ui| {
        ui.label(
            RichText::new(t(match (writing, last) {
                (true, false) => "The app is writing to the camera. Close it?",
                (true, true) => "Last warning: close during the write?",
                (false, false) => "The app is still working. Close it?",
                (false, true) => "Really close the app now?",
            }))
            .font(theme::font_display())
            .color(theme::engrave()),
        );
        if writing {
            widgets::red_box(ui, &[
                t(if last {
                    "The write continues in the background, but nobody tells you whether it worked. If it stops halfway, the camera may not start any more."
                } else {
                    "Keep the app open until it says that it is done. Closing it now can leave the camera with a half-written firmware."
                }).into(),
                t("Do not unplug the cable and do not switch the camera off.").into(),
            ]);
        } else {
            ui.add(egui::Label::new(t("The current task will not be finished. You will have to repeat it.")).wrap());
        }
        if last {
            let label = if writing {
                "I understand that the camera can be left half-written."
            } else {
                "I understand that the task is not finished."
            };
            widgets::checkbox(ui, &mut app.close_sure, RichText::new(t(label)), true);
        }
        ui.horizontal_wrapped(|ui| {
            stay = widgets::primary_shutter_cta(ui, t("Keep the app open"), true).clicked();
            let label = if last { "Close the app now" } else { "Close anyway…" };
            go = widgets::outline_cta(ui, t(label), !last || app.close_sure).clicked();
        });
    });
    if go && last {
        app.close_ask = None;
        app.allow_close = true;
        platform::set_busy(false);
        ctx.send_viewport_cmd(egui::ViewportCommand::Close);
    } else if go {
        app.close_ask = Some(true);
    } else if stay || modal.should_close() {
        app.close_ask = None;
        app.close_sure = false;
    }
}

/// Shown at every start. The app stays locked until the user agrees.
pub fn agreement(app: &mut RepackerApp, ctx: &egui::Context) {
    widgets::dialog(ctx, egui::Id::new("agreement"), 640., |ui| {
        ui.label(
            RichText::new(t("Read this first: high risk"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        widgets::red_box(ui, &DISCLAIMER.map(|text| t(text).to_owned()));
        ui.horizontal_wrapped(|ui| {
            if widgets::outline_cta(ui, t("I do not agree. Quit"), true).clicked() {
                ctx.send_viewport_cmd(egui::ViewportCommand::Close);
            }
            if widgets::primary_shutter_cta(ui, t("I understand and agree"), true).clicked() {
                app.agreed = true;
            }
        });
        // The language bar at the bottom is locked while this is open.
        theme::locale::selector(ui);
    });
}

/// One folder holds everything. It is asked at every start, because the app
/// stores nothing outside of it.
pub fn folder_dialog(app: &mut RepackerApp, ctx: &egui::Context) {
    let mut chosen = None;
    widgets::dialog(ctx, egui::Id::new("folder_dialog"), 640., |ui| {
        ui.label(
            RichText::new(t("Choose one folder for all files"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        for text in [
            "Backups, new firmware, settings and temporary files go into this folder. The app saves nothing anywhere else on this computer.",
            "Use a folder on the computer or on a drive you keep, with at least 2 GB free. Do not use the memory card.",
            "Choose the same folder every time. The app asks at every start, because it remembers nothing outside this folder.",
        ] {
            ui.add(egui::Label::new(RichText::new(t(text)).font(theme::font_body())).wrap());
        }
        if let Some(reason) = app.folder_error {
            ui.add(egui::Label::new(RichText::new(t(reason)).color(theme::verify_fail())).wrap());
        }
        let earlier = platform::earlier_folder();
        if let Some(path) = &earlier {
            ui.label(fill("Folder from an earlier version: {}", &[&portable_path(path)]));
        }
        // A folder on a card is refused, so the drives must be known first.
        let listed = app.drives_unanswered || !(app.detected_volumes.is_empty() && app.drive_scan.running());
        ui.horizontal_wrapped(|ui| {
            if widgets::outline_cta(ui, t("Quit"), true).clicked() {
                ctx.send_viewport_cmd(egui::ViewportCommand::Close);
            }
            if let Some(path) = earlier {
                if widgets::outline_cta(ui, t("Use the earlier folder"), listed).clicked() {
                    chosen = Some(path);
                }
            }
            if widgets::primary_shutter_cta(ui, t("Choose a folder…"), listed).clicked() {
                chosen = rfd::FileDialog::new()
                    .set_title(t("Choose one folder for all files"))
                    .pick_folder();
            }
        });
        theme::locale::selector(ui);
    });
    if let Some(folder) = chosen {
        app.open_folder(ctx, &folder);
    }
}
