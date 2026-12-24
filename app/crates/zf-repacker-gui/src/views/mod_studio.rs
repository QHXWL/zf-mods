use std::rc::Rc;

use crate::theme::locale::{fill, t, wifi_region_help};
use eframe::egui::{self, Frame, Margin, RichText, Shadow, Stroke, Ui};
use zf_repacker_core::modlib::{FeatureBankDescriptor, AF_BANK_ID, BASE_BANK_ID};
use zf_repacker_core::wifi_region::wifi_regions;

use crate::app::RepackerApp;
use crate::motion;
use crate::theme::{self, StatusTone};
use crate::widgets;

fn bank_category_badge(bank_id: &str) -> (&'static str, StatusTone) {
    match bank_id {
        BASE_BANK_ID => (t("Foundation"), StatusTone::Locked),
        "photo-shooting" => (t("Stills & Burst"), StatusTone::Pass),
        "video-log" => (t("Cinema & Log"), StatusTone::Locked),
        "focus-lens" => (t("Focus Assist"), StatusTone::Pass),
        "controls-picctrl" => (t("Controls & PicCtrl"), StatusTone::Locked),
        "shutter-shield" => (t("Hardware Safety"), StatusTone::Warn),
        "focus-spoof" => (t("LV 60 Hz & Z8 ID"), StatusTone::Pass),
        "qwerty-keyboard" => (t("Text Input"), StatusTone::Pass),

        _ => (t("Feature Bank"), StatusTone::Neutral),
    }
}

fn bank_version_badge(bank_id: &str) -> Option<&'static str> {
    match bank_id {
        "shutter-shield" | "focus-spoof" => Some("v0.5.4"),
        "qwerty-keyboard" | "video-log" => Some("v0.5.2"),
        "focus-lens" | "controls-picctrl" => Some("v0.5.1"),
        _ => None,
    }
}

pub fn render(app: &mut RepackerApp, ui: &mut Ui) {
    let library = Rc::clone(&app.lib_info);
    let banks = &library.banks;
    let optional_banks = banks.iter().filter(|b| !b.required && b.id != AF_BANK_ID);
    let total_opt_banks = optional_banks.clone().count();
    let enabled = optional_banks
        .clone()
        .filter(|b| app.selected_optional_banks.contains(&b.id))
        .count();
    ui.heading(t("Select Mods"));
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

    // 2. Borderless Porcelain Aide Strip: Quick Presets + Expand Toggle
    widgets::soft_bubble(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.horizontal_wrapped(|ui| {
            ui.label(
                RichText::new(t("Quick Presets"))
                    .font(theme::font_body_sm())
                    .strong()
                    .color(theme::engrave()),
            );
            ui.add_space(4.0);

            for (label, ids) in [
                (t("All banks"), None::<&[&str]>),
                (
                    t("Stills & focus"),
                    Some(&[
                        "photo-shooting",
                        "focus-lens",
                        "focus-spoof",
                        "controls-picctrl",
                    ]),
                ),
                (t("Cinema & log"), Some(&["video-log", "controls-picctrl"])),
                (t("Essentials only"), Some(&[])),
            ] {
                let selected = ids.map_or(enabled == total_opt_banks, |ids| {
                    enabled == ids.len()
                        && ids
                            .iter()
                            .all(|id| app.selected_optional_banks.contains(*id))
                });
                if widgets::chip_button(ui, label, selected).clicked() {
                    app.selected_optional_banks.retain(|id| id == AF_BANK_ID);
                    if let Some(ids) = ids {
                        app.selected_optional_banks
                            .extend(ids.iter().map(|id| id.to_string()));
                    } else {
                        app.selected_optional_banks
                            .extend(optional_banks.clone().map(|b| b.id.clone()));
                    }
                    app.mark_prefs_changed();
                }
            }
            let expanded = banks
                .iter()
                .filter(|b| b.id != AF_BANK_ID)
                .all(|b| app.expanded_banks.contains(&b.id));
            if widgets::chip_button(
                ui,
                if expanded {
                    t("Collapse all")
                } else {
                    t("Inspect all")
                },
                expanded,
            )
            .clicked()
            {
                app.expanded_banks.clear();
                if !expanded {
                    app.expanded_banks.extend(
                        banks
                            .iter()
                            .filter(|b| b.id != AF_BANK_ID)
                            .map(|b| b.id.clone()),
                    );
                }
            }
        });
    });
    let base_bank = banks.iter().find(|b| b.required || b.id == BASE_BANK_ID);
    // 3. Locked Foundation Card: Essentials + Fenestra (Always Included)
    if let Some(base) = base_bank {
        render_essentials_strip(app, ui, base);
        ui.add_space(8.0);
    }

    // 4. Section Label for the Selectable Grouped Banks
    ui.horizontal(|ui| {
        ui.label(
            RichText::new(t("Optional mod banks"))
                .font(egui::FontId::proportional(15.5))
                .strong()
                .color(theme::engrave()),
        );
        ui.label(
            RichText::new(fill("{} / {} enabled", &[&enabled, &total_opt_banks]))
                .font(theme::font_body_sm())
                .color(theme::graphite()),
        );
    });
    ui.add_space(8.0);

    // 5. Crisp 2-Column Porcelain Deck Card Grid for the Selectable Grouped Banks
    let gap = 8.0;
    let avail_w = ui.available_width().max(560.0);
    let use_two_cols = avail_w >= 740.0;
    let col_w = if use_two_cols {
        (avail_w - gap) * 0.5
    } else {
        avail_w
    };

    if use_two_cols {
        let mut remaining = optional_banks.peekable();
        while remaining.peek().is_some() {
            ui.horizontal_top(|ui| {
                ui.spacing_mut().item_spacing.x = gap;
                for bank in remaining.by_ref().take(2) {
                    ui.allocate_ui_with_layout(
                        egui::vec2(col_w, 0.0),
                        egui::Layout::top_down(egui::Align::LEFT),
                        |ui| {
                            ui.set_width(col_w);
                            render_optional_bank_card(app, ui, bank);
                        },
                    );
                }
            });
            ui.add_space(gap);
        }
    } else {
        for bank in optional_banks {
            render_optional_bank_card(app, ui, bank);
            ui.add_space(12.0);
        }
    }
    render_wifi_region_card(app, ui);
}

/// Not a mod bank: presets, "All banks" and updates never switch it on.
fn render_wifi_region_card(app: &mut RepackerApp, ui: &mut Ui) {
    widgets::flat_panel(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.horizontal_wrapped(|ui| {
            let mut on = app.wifi_region_on;
            if widgets::machined_toggle(ui, "wifi-region", t("Wi-Fi region"), &mut on, false) {
                app.wifi_region_on = on;
                app.mark_prefs_changed();
            }
            ui.label(
                RichText::new(t("Wi-Fi region"))
                    .font(egui::FontId::proportional(16.5))
                    .strong()
                    .color(theme::engrave()),
            );
            widgets::status_pill(ui, t("Wireless"), StatusTone::Warn);
        });
        ui.add_space(6.0);
        ui.label(
            RichText::new(t("Choose which Wi-Fi channels the camera uses"))
                .font(theme::font_body_sm())
                .color(theme::graphite()),
        );
        if !app.wifi_region_on {
            return;
        }
        ui.add_space(6.0);
        ui.horizontal_wrapped(|ui| {
            let before = app.wifi_region.clone();
            let picker = egui::ComboBox::from_id_salt("wifi_region")
                .width(96.)
                .height(420.)
                .selected_text(before.as_str())
                .show_ui(ui, |ui| {
                    widgets::popup(ui);
                    for region in wifi_regions() {
                        let row = ui.selectable_value(&mut app.wifi_region, region.into(), region);
                        widgets::feedback(ui, &row);
                        if row.clicked() {
                            // A choice by keyboard or VoiceOver is no mouse click, so the list would stay open.
                            ui.memory_mut(|m| m.close_popup());
                        }
                    }
                })
                .response;
            widgets::feedback(ui, &picker);
            if before != app.wifi_region {
                app.mark_prefs_changed();
            }
            let link = ui.hyperlink_to(t("What do these numbers mean?  ↗"), wifi_region_help());
            widgets::feedback(ui, &link);
        });
        ui.add_space(6.0);
        widgets::amber_box(ui, &[t(WIFI_WARNING).into()]);
    });
}

const WIFI_WARNING: &str = "Choose a number that is allowed where you are. Channels and power limits are set by law and differ by country. A wrong region can be illegal and can disturb other radio users such as weather radar.";

fn render_essentials_strip(app: &mut RepackerApp, ui: &mut Ui, bank: &FeatureBankDescriptor) {
    widgets::flat_panel(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.horizontal_wrapped(|ui| {
            let mut always_on = true;
            widgets::machined_toggle(ui, &bank.id, t(&bank.name), &mut always_on, true);

            ui.label(
                RichText::new(t(&bank.name))
                    .font(egui::FontId::proportional(16.5))
                    .strong()
                    .color(theme::engrave()),
            );
            widgets::status_pill(ui, t("Always On"), StatusTone::Locked);
            widgets::status_pill(
                ui,
                &fill("{} core mods", &[&bank.features.len()]),
                StatusTone::Pass,
            );
        });

        ui.add_space(6.0);
        ui.label(
            RichText::new(t(&bank.tagline))
                .font(theme::font_body_sm())
                .color(theme::graphite()),
        );

        render_bank_feature_drawer(app, ui, bank);
    });
}

fn render_optional_bank_card(app: &mut RepackerApp, ui: &mut Ui, bank: &FeatureBankDescriptor) {
    let mut active = app.selected_optional_banks.contains(&bank.id);
    let (cat_label, cat_tone) = bank_category_badge(&bank.id);

    let emphasis = motion::switch(
        ui.ctx(),
        egui::Id::new(("mod", &bank.id)),
        active,
        motion::CARD,
    );
    let border_stroke = Stroke::new(
        1_f32,
        theme::lerp_color(theme::hair(), theme::hair_strong(), emphasis),
    );

    Frame::new()
        .fill(theme::panel())
        .stroke(border_stroke)
        .corner_radius(theme::radius_panel())
        .shadow(Shadow {
            offset: [0, 3],
            blur: 10,
            spread: 0,
            color: theme::card_shadow(),
        })
        .inner_margin(Margin::same(16))
        .show(ui, |ui| {
            ui.set_width(ui.available_width());

            // Row 1: Category pill + version badge + right-aligned Toggle
            ui.horizontal_wrapped(|ui| {
                widgets::status_pill(ui, cat_label, cat_tone);
                if let Some(vbadge) = bank_version_badge(&bank.id) {
                    widgets::status_pill(ui, vbadge, StatusTone::Pass);
                }
                let count_lbl = if bank.features.len() == 1 {
                    t("1 mod").to_string()
                } else {
                    fill("{} mods", &[&bank.features.len()])
                };
                // Keep the localized count and switch together, even in the narrowest grid cell.
                let count_width = ui
                    .painter()
                    .layout_no_wrap(count_lbl.clone(), theme::font_mono_sm(), theme::graphite())
                    .size()
                    .x;
                if ui.available_size_before_wrap().x
                    < count_width + ui.spacing().item_spacing.x + 50.
                {
                    ui.end_row();
                }
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if widgets::machined_toggle(ui, &bank.id, t(&bank.name), &mut active, false) {
                        app.toggle_optional_bank(&bank.id, active);
                    }
                    ui.label(RichText::new(count_lbl).font(theme::font_mono_sm()).color(
                        if active {
                            theme::engrave()
                        } else {
                            theme::graphite_dim()
                        },
                    ));
                });
            });

            // Row 2: Clickable Bank Title
            let title_resp = ui
                .add(
                    egui::Label::new(
                        RichText::new(t(&bank.name))
                            .font(egui::FontId::proportional(17.5))
                            .strong()
                            .color(if active {
                                theme::engrave()
                            } else {
                                theme::graphite()
                            }),
                    )
                    .sense(egui::Sense::click()),
                )
                .on_hover_cursor(egui::CursorIcon::PointingHand);
            widgets::feedback(ui, &title_resp);
            if title_resp.clicked() {
                active = !active;
                app.toggle_optional_bank(&bank.id, active);
            }

            ui.add_space(4.0);

            // Leave egui's one-point text rounding allowance inside the column.
            ui.scope(|ui| {
                ui.set_max_width(ui.available_width() - 1.);
                ui.label(
                    RichText::new(t(&bank.tagline))
                        .font(theme::font_body_sm())
                        .color(theme::graphite()),
                );
            });

            widgets::hairline_sep(ui);
            ui.add_space(4.0);

            render_bank_feature_drawer(app, ui, bank);
        });
}

fn render_bank_feature_drawer(app: &mut RepackerApp, ui: &mut Ui, bank: &FeatureBankDescriptor) {
    let is_expanded = app.expanded_banks.contains(&bank.id);
    ui.horizontal_wrapped(|ui| {
        let exp_lbl = if is_expanded {
            t("Hide Included Mods").to_string()
        } else if bank.features.len() == 1 {
            t("Inspect 1 Mod").to_string()
        } else {
            fill("Inspect {} Mods", &[&bank.features.len()])
        };
        if widgets::chip_button(ui, &exp_lbl, is_expanded).clicked() {
            if is_expanded {
                app.expanded_banks.remove(&bank.id);
            } else {
                app.expanded_banks.insert(bank.id.clone());
            }
        }
    });

    let id = ui.id().with(("bank_drawer", &bank.id));
    motion::reveal(
        ui,
        id,
        app.expanded_banks.contains(&bank.id),
        motion::SHEET,
        |ui| {
            ui.add_space(8.);
            Frame::new()
                .fill(theme::panel_hover())
                .corner_radius(theme::radius_bubble())
                .inner_margin(Margin::symmetric(12, 10))
                .show(ui, |ui| {
                    ui.set_width(ui.available_width());
                    for (i, feat) in bank.features.iter().enumerate() {
                        if i > 0 {
                            ui.add_space(3.0);
                        }
                        ui.horizontal_wrapped(|ui| {
                            ui.label(
                                RichText::new(&feat.id)
                                    .font(theme::font_mono_sm())
                                    .color(theme::graphite()),
                            );
                            ui.label(
                                RichText::new(t(&feat.title))
                                    .font(theme::font_body_sm())
                                    .color(theme::engrave()),
                            );
                        });
                    }
                });
        },
    );
}
