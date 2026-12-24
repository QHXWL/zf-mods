use crate::theme::locale::{fill, t};
use eframe::egui::{self, RichText, Ui};

use crate::app::{ActiveTab, RepackerApp};
use crate::theme::{self, StatusTone};
use crate::views::{build_eg, shared};
use crate::widgets::{self, ShoulderLcdConfig};

pub fn render(
    app: &mut RepackerApp,
    ctx: &egui::Context,
    ui: &mut Ui,
    resolved: Option<&zf_repacker_core::modlib::ResolvedBankSelection>,
) {
    // Compact Source Toggle for Option B (Selected Mod Banks vs Custom Modded .eg.bin)
    widgets::soft_bubble(ui, |ui| {
        ui.horizontal_wrapped(|ui| {
            ui.label(
                RichText::new(t("Build source:"))
                    .font(theme::font_body_sm())
                    .strong()
                    .color(theme::engrave()),
            );
            if widgets::chip_button(ui, t("Selected mod banks"), !app.build_fw_custom_eg).clicked()
            {
                app.build_fw_custom_eg = false;
            }
            if widgets::chip_button(ui, t("Custom .eg.bin"), app.build_fw_custom_eg).clicked() {
                app.build_fw_custom_eg = true;
            }
        });
    });

    ui.add_space(10.0);

    if app.build_fw_custom_eg {
        build_eg::render(app, ctx, ui);
        return;
    }

    render_selected_banks_build(app, ctx, ui, resolved);
}

fn render_selected_banks_build(
    app: &mut RepackerApp,
    ctx: &egui::Context,
    ui: &mut Ui,
    resolved: Option<&zf_repacker_core::modlib::ResolvedBankSelection>,
) {
    let active_features = resolved
        .as_ref()
        .map(|r| r.total_features)
        .unwrap_or_default();
    let footprint_bytes = app.effective_mod_footprint_bytes(resolved);
    let key_req_reason = if resolved.is_some() {
        t("all SD-card firmware mod builds")
    } else {
        t("Invalid bank selection")
    };

    let mut ready_segs: usize = if resolved.is_some() { 4 } else { 0 };
    if app.is_stock_ready() {
        ready_segs += 5;
    }
    if app.keys_allow_build() {
        ready_segs += 3;
    }

    let big_digits = format!("{active_features}");
    let version = crate::app_version();
    let tags = [version.as_str(), t("SD card"), t("Updatable")];
    let meter_cap = if resolved.is_none() {
        t("Invalid bank selection")
    } else if ready_segs == 12 {
        t("Ready to build")
    } else if !app.is_stock_ready() {
        t("Select stock FW")
    } else {
        app.key_block_reason()
            .unwrap_or_else(|| t("Select key file"))
    };
    let subtitle_label = t("SD Card FW Build");
    let ver_str = fill("Target {}", &[&app.build_version()]);

    // 1. Porcelain Deck Hero Summary Card
    widgets::shoulder_lcd(
        ui,
        &ShoulderLcdConfig {
            big_digits: &big_digits,
            subtitle_label,
            bracket_text: &ver_str,
            tags: &tags,
            footprint_bytes,
            scale_label: t(
                "Outputs verified Z_f_0301.bin for camera SD-card update (no USB required)",
            ),
            meter_filled: ready_segs,
            build: app.running_build().map(|(_, state)| state),
            meter_caption: meter_cap,
        },
    );

    ui.add_space(6.0);
    widgets::knurled_divider(ui);
    ui.add_space(6.0);

    if let Some(err) = &app.lib_load_error {
        widgets::flat_panel(ui, |ui| {
            ui.label(
                RichText::new(fill(
                    "[FAIL] Embedded mod library failed to load: {}",
                    &[&err],
                ))
                .font(theme::font_mono())
                .color(theme::verify_fail()),
            );
        });
        return;
    }

    shared::render_build_result(app, ui);

    // 4. Stock Firmware, Mandatory Key, Locked 03.01.XX Version, Save Location & SD Card Target
    widgets::flat_panel(ui, |ui| {
        let mode_badge = if resolved.is_none() {
            (t("Invalid bank selection"), StatusTone::Fail)
        } else if app.running_build().is_some() {
            (t("Building & Verifying..."), StatusTone::Neutral)
        } else if app.can_build(true) {
            (t("Ready to build"), StatusTone::Pass)
        } else if !app.is_stock_ready() {
            (t("Stock FW needed"), StatusTone::Warn)
        } else {
            (
                app.key_block_reason().unwrap_or_else(|| t("Key required")),
                StatusTone::Warn,
            )
        };
        widgets::section_header(
            ui,
            "1",
            t("Firmware, Key, Version & SD Card"),
            Some(mode_badge),
        );

        shared::render_simple_stock_row(app, ctx, ui);
        widgets::hairline_sep(ui);

        shared::render_simple_key_row(app, ctx, ui, Some(key_req_reason));
        if !app.is_keys_ready() {
            ui.horizontal_wrapped(|ui| {
                ui.label(
                    RichText::new(t("USB installation is also available."))
                        .font(theme::font_body_sm())
                        .color(theme::graphite()),
                );
                if widgets::chip_button(ui, t("Switch to USB SAPP Flash"), false).clicked() {
                    app.set_tab(ActiveTab::SappFlash);
                }
            });
        }
        widgets::hairline_sep(ui);

        shared::render_build_destination(app, ui);
    });
}

pub fn dock(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui, valid_banks: bool) {
    let enabled = app.can_build(valid_banks);
    let running = app.running_build().is_some();
    let label = if running {
        t("Building & Verifying...").into()
    } else {
        fill(
            if app.build_fw_custom_eg {
                "Build from EG ({})"
            } else {
                "Build Firmware ({})"
            },
            &[&app.build_version()],
        )
    };
    ui.horizontal_wrapped(|ui| {
        if widgets::primary_shutter_cta(ui, &label, enabled).clicked() {
            app.start_build(ctx, false, valid_banks);
        }
        if !app.detected_volumes.is_empty() {
            ui.add_space(10.);
            if let Some(vol) = app.selected_sd_volume() {
                let copy = if vol.drive_type.is_sd_card() {
                    t("Build & copy to SD").to_owned()
                } else {
                    fill("Build & copy to {}", &[&t(vol.drive_type.badge())])
                };
                if widgets::hold_to_confirm_sd_button(
                    ui,
                    (app.build_fw_custom_eg, vol.path.as_path()),
                    &copy,
                    if app
                        .running_build()
                        .is_some_and(|(_, state)| state.is_copying())
                    {
                        t("Copying to drive")
                    } else {
                        t("Building & Verifying...")
                    },
                    enabled && app.can_stage(),
                    running,
                ) {
                    app.fw_copy_review = true;
                }
            }
            shared::sd_target_picker(app, ui);
        }
    });
    if let Some((source, state)) = app.running_build() {
        ui.add_space(6.);
        ui.label(
            RichText::new(format!("{source} · {} · {}", state.percent(), state.label))
                .font(theme::font_mono_sm())
                .color(theme::engrave()),
        );
        widgets::build_bar(ui, state);
    }
}

/// Holding the button is the first confirmation. This is the second.
pub fn copy_review(app: &mut RepackerApp, ctx: &egui::Context, valid_banks: bool) {
    let target = app
        .selected_sd_volume()
        .map(|v| format!("{} · {}", v.name, v.capacity_display));
    let (mut go, mut back) = (false, false);
    let modal = widgets::dialog(ctx, egui::Id::new("fw_copy_review"), 520., |ui| {
        ui.label(
            RichText::new(t("Last warning"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        widgets::red_box(
            ui,
            &[
                fill(
                    "Z_f_0301.bin will be copied to {}. Installing it changes the camera's firmware.",
                    &[&target.as_deref().unwrap_or("?")],
                ),
                t("It can potentially brick the camera. The author is not responsible for anything that happens.").into(),
                t("This way makes no backup of the camera. Make one over USB first.").into(),
            ],
        );
        ui.horizontal_wrapped(|ui| {
            back = widgets::outline_cta(ui, t("Go back"), true).clicked();
            let ready = app.can_build(valid_banks) && app.can_stage();
            go = widgets::primary_shutter_cta(ui, t("Build and copy"), ready).clicked();
        });
    });
    if go {
        app.fw_copy_review = false;
        app.start_build(ctx, true, valid_banks);
    } else if back || modal.should_close() {
        app.fw_copy_review = false;
    }
}

/// Shown once when the SD card way is opened. The user decides.
pub fn backup_advice(app: &mut RepackerApp, ctx: &egui::Context) {
    let (mut backup, mut skip) = (false, false);
    let modal = widgets::dialog(ctx, egui::Id::new("sd_backup_advice"), 560., |ui| {
        ui.label(
            RichText::new(t("Back up the camera first?"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        for text in [
            "The SD card way makes no backup. Please back up the camera first, in step 4 (Back up) over USB with SAPP: at least SNOR.",
            "SNOR holds the settings and the factory calibration of this one camera. Nikon's update file cannot bring them back.",
            "The app saves everything in one go: SNOR, EG and the bootloader. It only reads from the camera.",
        ] {
            ui.add(egui::Label::new(t(text)).wrap());
        }
        ui.horizontal_wrapped(|ui| {
            skip = widgets::outline_cta(ui, t("Continue without a backup"), true).clicked();
            backup = widgets::primary_shutter_cta(ui, t("Go to the backup (step 4)"), true).clicked();
        });
    });
    if backup {
        app.go_to_backup();
    } else if skip || modal.should_close() {
        app.sd_backup_ask = false;
    }
}
