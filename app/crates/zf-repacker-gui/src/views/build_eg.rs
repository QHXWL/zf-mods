use crate::theme::locale::{fill, t};

use eframe::egui::{self, RichText, Ui};
use zf_repacker_core::classify::DetectedFileKind;
use zf_repacker_core::constants::EG_PAYLOAD_SIZE;

use crate::app::{ProbeSlot, RepackerApp};
use crate::theme::{self, StatusTone};
use crate::views::shared;
use crate::widgets::{self, ShoulderLcdConfig};

pub fn render(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    let eg_valid = app.is_eg_ready();
    let is_stock_eg = app.is_unmodded_stock_eg();
    let stock_ready = app.is_stock_ready();
    let keys_ready = app.keys_allow_build();

    let mut ready_segs: usize = 3; // Locked 03.01.XX + Auto Output always ready
    if stock_ready {
        ready_segs += 3;
    }
    if eg_valid {
        ready_segs += 3;
    }
    if keys_ready {
        ready_segs += 3;
    }

    let big_digits = if is_stock_eg {
        t("No")
    } else if eg_valid {
        "OK"
    } else {
        "--"
    };
    let ver_str = fill("Target {}", &[&app.build_version()]);
    let tags = [t("EG repack"), "C 3.01", t("Updatable")];
    let meter_cap = if ready_segs == 12 {
        t("Ready to build")
    } else if is_stock_eg {
        t("Stock EG blocked")
    } else {
        app.key_block_reason().unwrap_or_else(|| t("Select inputs"))
    };

    widgets::shoulder_lcd(
        ui,
        &ShoulderLcdConfig {
            big_digits,
            subtitle_label: t("SD Card FW Build · Custom .eg.bin"),
            bracket_text: &ver_str,
            tags: &tags,
            footprint_bytes: if eg_valid { EG_PAYLOAD_SIZE } else { 0 },
            scale_label: t("Modded EG only · Auto-seals all 3 version sites + CRC-16 + SHA-1"),
            meter_filled: ready_segs,
            build: app.running_build().map(|(_, state)| state),
            meter_caption: meter_cap,
        },
    );

    ui.add_space(6.0);
    widgets::knurled_divider(ui);
    ui.add_space(6.0);

    shared::render_build_result(app, ui);

    // 2. Single Clean Essential Panel (4 simple rows)
    widgets::flat_panel(ui, |ui| {
        let badge = if app.running_build().is_some() {
            (t("Building & Verifying..."), StatusTone::Neutral)
        } else if ready_segs == 12 {
            (t("Ready"), StatusTone::Pass)
        } else {
            (t("Select files"), StatusTone::Neutral)
        };
        widgets::section_header(ui, "1", t("Essential Inputs & Version"), Some(badge));

        // Row 1: Stock Firmware
        shared::render_simple_stock_row(app, ctx, ui);
        widgets::hairline_sep(ui);

        // Row 2: Modded .eg.bin
        ui.horizontal_wrapped(|ui| {
            ui.label(
                RichText::new(t("MODDED .EG.BIN"))
                    .font(theme::font_mono_sm())
                    .strong()
                    .color(theme::engrave()),
            );

            if app.eg.probing {
                widgets::status_pill(ui, t("CHECKING..."), StatusTone::Neutral);
            } else if is_stock_eg {
                widgets::status_pill(ui, t("UNMODDED STOCK BLOCKED"), StatusTone::Fail);
                ui.label(
                    RichText::new(t("Rebuilding unmodded stock firmware with only a version change is disabled."))
                        .font(theme::font_body_sm())
                        .color(theme::verify_fail()),
                );
            } else if eg_valid {
                widgets::status_pill(ui, t("MODDED EG READY"), StatusTone::Pass);
                ui.label(
                    RichText::new(shared::short_display_path(&app.eg.path))
                        .font(theme::font_mono_sm())
                        .color(theme::graphite()),
                )
                .on_hover_text(crate::prefs::portable_path(std::path::Path::new(app.eg.path.trim())));
            } else if app.eg.path.trim().is_empty() {
                ui.label(
                    RichText::new(t("Drop or select modded development.eg.bin"))
                        .font(theme::font_body_sm())
                        .color(theme::graphite()),
                );
            } else {
                widgets::status_pill(ui, t("CHECK FILE"), StatusTone::Warn);
                ui.label(
                    RichText::new(shared::short_display_path(&app.eg.path))
                        .font(theme::font_mono_sm())
                        .color(theme::verify_warn()),
                );
            }

            {
                if !app.eg.path.trim().is_empty()
                    && widgets::chip_button(ui, t("Clear"), false).clicked()
                {
                    app.clear_slot(ProbeSlot::Eg);
                }
                if widgets::secondary_button(
                    ui,
                    if eg_valid {
                        t("Change Modded EG...")
                    } else {
                        t("Select Modded EG...")
                    },
                    true,
                )
                .clicked()
                {
                    if let Some(p) = rfd::FileDialog::new()
                        .set_title(t("Select modded Nikon Zf .eg.bin / .bi"))
                        .add_filter(t("EG Firmware"), &["bin", "bi", "eg"])
                        .pick_file()
                    {
                        app.eg.path = p.display().to_string();
                        app.trigger_classify_slot(ctx, ProbeSlot::Eg);
                    }
                }
            }
        });

        // Auto-fix if user accidentally picked Stock Z_f_0301.bin in the EG slot
        if !eg_valid && !app.eg.probing {
            if let Some(cls) = &app.eg.class {
                if matches!(cls.kind, DetectedFileKind::StockC301Package { .. }) {
                    ui.horizontal_wrapped(|ui| {
                        ui.label(
                            RichText::new(t("That is stock Z_f_0301.bin, not a modded .eg.bin."))
                                .font(theme::font_body_sm())
                                .color(theme::verify_warn()),
                        );
                        if widgets::chip_button(ui, t("Move to Stock Firmware ->"), false).clicked()
                        {
                            app.move_eg_to_stock(ctx);
                        }
                    });
                }
            }
        }

        // Optional CRC-16 auto-repair toggle for candidate .eg.bin
        ui.add_space(4.0);
        widgets::checkbox(
            ui,
            &mut app.fix_eg_crc,
            RichText::new(t(
                "Recompute candidate EG CRC-16/XMODEM automatically if invalid (--fix-eg-crc)",
            ))
            .font(theme::font_body_sm())
            .color(theme::graphite()),
            true,
        );

        widgets::hairline_sep(ui);

        // Row 3: Key File
        shared::render_simple_key_row(app, ctx, ui, Some(t("repacking custom .eg.bin")));
        widgets::hairline_sep(ui);

        shared::render_build_destination(app, ui);
    });
}
