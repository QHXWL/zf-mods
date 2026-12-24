use std::rc::Rc;

use crate::theme::locale::{fill, t};
use eframe::egui::{Frame, Margin, RichText, Shadow, Stroke, Ui};
use zf_repacker_core::modlib::{AfModelSelection, AfSlotDescriptor, AF_BANK_ID};

use crate::app::RepackerApp;
use crate::theme::{self, StatusTone};
use crate::widgets;

pub fn render(app: &mut RepackerApp, ui: &mut Ui) {
    let af_bank_on = app.selected_optional_banks.contains(AF_BANK_ID);
    ui.heading(t("AF Models Mode"));
    ui.horizontal_wrapped(|ui| {
        if widgets::chip_button(ui, t("Stock Nikon AF (Unmodified)"), !af_bank_on).clicked() {
            app.apply_af_preset(AfModelSelection::all_stock());
        }
        if widgets::chip_button(ui, t("Custom Optimized AF Models"), af_bank_on).clicked()
            && !af_bank_on
        {
            app.apply_af_preset(AfModelSelection::default_recommended());
        }
    });
    let custom = app.selected_optional_banks.contains(AF_BANK_ID);
    let show = crate::motion::arrival(ui, ui.id().with(("af_mode", custom)), crate::motion::CARD);
    ui.multiply_opacity(0.78 + 0.22 * show);
    if !custom {
        widgets::flat_panel(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.label(t(
                "All seven slots use Nikon C 3.01. Custom starts with the recommended profile.",
            ));
            for (i, slot) in app.lib_info.af_slots.iter().enumerate() {
                ui.label(fill("Slot {}    {}", &[&(i + 1), &t(&slot.name)]));
            }
        });
        return;
    }
    widgets::soft_bubble(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.horizontal_wrapped(|ui| {
            if widgets::chip_button(
                ui,
                t("Recommended All 7"),
                app.af_selection.is_default_recommended(),
            )
            .clicked()
            {
                app.apply_af_preset(AfModelSelection::default_recommended());
            }
            let mut preset = AfModelSelection::default_recommended();
            for (label, id) in [
                (t("Bird V4 (YCX81)"), "v4"),
                (t("Eye-Focused Birding"), "v3_cal"),
                (t("Dense Woods"), "v3"),
                (t("Open-Sky BIF"), "v2"),
            ] {
                preset.set("bird", id);
                let selected = af_bank_on && app.af_selection == preset;
                if widgets::chip_button(ui, label, selected).clicked() {
                    app.apply_af_preset(preset.clone());
                }
            }

            if widgets::chip_button(ui, t("All Stock"), false).clicked() {
                app.apply_af_preset(AfModelSelection::all_stock());
            }
        });
    });
    let library = Rc::clone(&app.lib_info);
    for (idx, slot) in library.af_slots.iter().enumerate() {
        ui.push_id(&slot.id, |ui| render_af_slot_card(app, ui, idx, slot));
    }
}

fn render_af_slot_card(app: &mut RepackerApp, ui: &mut Ui, idx: usize, slot: &AfSlotDescriptor) {
    let current_vid = app.af_selection.variant_for(&slot.id);
    let mut next_variant = None;
    let current_var = slot
        .variants
        .iter()
        .find(|v| v.id == current_vid)
        .or_else(|| slot.variants.first());

    let is_stock = current_var.map(|v| v.is_stock).unwrap_or(true);
    let is_def = current_var.map(|v| v.is_default).unwrap_or(false);
    let slot_badge = if is_stock {
        (t("Stock"), StatusTone::Neutral)
    } else if is_def {
        (t("Recommended"), StatusTone::Pass)
    } else {
        (t("Custom"), StatusTone::Warn)
    };

    let emphasis = crate::motion::switch(
        ui.ctx(),
        ui.id().with("variant"),
        !is_stock,
        crate::motion::CARD,
    );
    Frame::new()
        .fill(theme::panel())
        .stroke(Stroke::new(
            1_f32,
            theme::lerp_color(theme::hair(), theme::hair_strong(), emphasis),
        ))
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
            widgets::section_header(
                ui,
                &fill("Slot {}", &[&(idx + 1)]),
                t(&slot.name),
                Some(slot_badge),
            );

            ui.horizontal_wrapped(|ui| {
                for var in slot
                    .variants
                    .iter()
                    .filter(|v| v.is_stock)
                    .chain(slot.variants.iter().filter(|v| !v.is_stock))
                {
                    let selected = current_vid == var.id;
                    if widgets::chip_button(
                        ui,
                        if var.is_stock {
                            t("Stock Nikon C 3.01 (Unmodified)")
                        } else {
                            t(&var.label)
                        },
                        selected,
                    )
                    .clicked()
                    {
                        next_variant = Some(var.id.as_str());
                    }
                }
            });

            if let Some(var) = current_var {
                crate::motion::slot_details(ui, |ui| {
                    let amount =
                        crate::motion::arrival(ui, ui.id().with(current_vid), crate::motion::CARD);
                    ui.multiply_opacity(0.8 + 0.2 * amount);
                    ui.add_space(6.0);
                    ui.label(
                        RichText::new(fill("Best for: {}", &[&t(&var.best_for)]))
                            .font(theme::font_body_sm())
                            .color(theme::engrave()),
                    );
                    ui.label(
                        RichText::new(format!("{}  —  {}", t(&var.strengths), t(&var.tradeoffs)))
                            .font(theme::font_body_sm())
                            .color(theme::graphite()),
                    );
                    if !var.source_repo.is_empty() {
                        ui.add_space(4.0);
                        let link = ui.hyperlink_to(
                            fill("Model by {}  ↗", &[&var.source_author]),
                            &var.source_repo,
                        );
                        widgets::feedback(ui, &link);
                    }
                });
            }
        });
    if let Some(id) = next_variant {
        app.set_af_slot_variant(&slot.id, id);
    }
}
