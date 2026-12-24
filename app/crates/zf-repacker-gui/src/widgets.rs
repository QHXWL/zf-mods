use crate::theme::locale::{fill, t};
use eframe::egui::{
    self, Align2, Color32, CursorIcon, FontId, Frame, Id, Margin, Pos2, Rect, Response, RichText,
    Sense, Shadow, Stroke, StrokeKind, Ui, Vec2,
};

use crate::motion;
use crate::theme::{self, StatusTone};

// =============================================================================
// Formatting Helpers
// =============================================================================

pub fn format_bytes_compact(bytes: usize) -> String {
    if bytes >= 1_048_576 {
        format!("{:.2} MB", bytes as f64 / 1_048_576.0)
    } else if bytes >= 1_024 {
        format!("{:.1} KB", bytes as f64 / 1_024.0)
    } else {
        format!("{bytes} B")
    }
}

// =============================================================================
// Porcelain Deck Hero Summary Card (calm white card, clean figure + progress)
// =============================================================================

pub struct ShoulderLcdConfig<'a> {
    pub big_digits: &'a str,
    pub subtitle_label: &'a str,
    pub bracket_text: &'a str,
    pub tags: &'a [&'a str],
    pub footprint_bytes: usize,
    pub scale_label: &'a str,
    pub meter_filled: usize,
    pub build: Option<&'a crate::app::BuildState>,
    pub meter_caption: &'a str,
}

pub fn shoulder_lcd(ui: &mut Ui, cfg: &ShoulderLcdConfig<'_>) {
    let avail_w = ui.available_width().max(560.0);
    let height = 122.0;
    let (rect, _) = ui.allocate_exact_size(Vec2::new(avail_w, height), Sense::hover());
    let p = ui.painter();

    // Crisp white Porcelain Deck card with soft lift border
    p.rect_filled(rect, theme::RADIUS_PANEL, theme::panel());
    p.rect_stroke(
        rect,
        theme::RADIUS_PANEL,
        Stroke::new(1.0_f32, theme::hair_strong()),
        StrokeKind::Inside,
    );

    let left_x = rect.left() + 24.0;
    let top_y = rect.top() + 18.0;

    // Calm secondary section label
    p.text(
        Pos2::new(left_x, top_y),
        Align2::LEFT_TOP,
        cfg.subtitle_label,
        FontId::proportional(13.5),
        theme::graphite(),
    );

    let figure = Rect::from_min_size(Pos2::new(left_x, top_y + 22.), Vec2::new(86., 53.));
    counter(
        ui,
        ui.id().with("feature_count"),
        figure,
        cfg.big_digits,
        FontId::proportional(44.),
        theme::engrave(),
    );
    let meta_x = figure.right() + 12.;
    p.text(
        Pos2::new(meta_x, top_y + 26.0),
        Align2::LEFT_TOP,
        cfg.bracket_text,
        FontId::proportional(16.5),
        theme::engrave(),
    );

    let mut tag_x = meta_x;
    let tag_y = top_y + 52.0;
    for (idx, tag) in cfg.tags.iter().take(3).enumerate() {
        let (bg, fg) = match idx {
            0 => (theme::tint_mist(), theme::mist_ink()),
            1 => (theme::tint_pass(), theme::verify_pass()),
            _ => (theme::panel_hover(), theme::graphite()),
        };
        let galley = p.layout_no_wrap(tag.to_string(), theme::font_tag(), fg);
        let tw = galley.size().x + 16.0;
        let th = 22.0;
        let tag_rect = Rect::from_min_size(Pos2::new(tag_x, tag_y), Vec2::new(tw, th));
        p.rect_filled(tag_rect, theme::RADIUS_TAG, bg);
        p.galley(
            Pos2::new(
                tag_rect.left() + 8.0,
                tag_rect.center().y - galley.size().y * 0.5,
            ),
            galley,
            fg,
        );
        tag_x += tw + 8.0;
    }

    // Bottom subtle rationale line
    p.text(
        Pos2::new(left_x, rect.bottom() - 16.0),
        Align2::LEFT_CENTER,
        cfg.scale_label,
        FontId::proportional(12.5),
        theme::graphite(),
    );

    // Right column: Footprint stat + clean Porcelain progress pill bar + single terracotta live dot
    let right_x = rect.right() - 24.0;
    let meter_w = 210.0_f32.min((rect.width() - (tag_x - rect.left()) - 40.0).max(0.0));
    if meter_w >= 140.0 {
        let meter_left = right_x - meter_w;
        let footprint_str = if cfg.footprint_bytes > 0 {
            fill(
                "Payload · {}",
                &[&format_bytes_compact(cfg.footprint_bytes)],
            )
        } else {
            t("Ready to configure").to_string()
        };
        p.text(
            Pos2::new(right_x, top_y + 2.0),
            Align2::RIGHT_TOP,
            footprint_str,
            FontId::monospace(12.5),
            theme::graphite(),
        );

        let ready = cfg.build.is_none() && cfg.meter_filled == 12;
        let target = cfg
            .build
            .map_or(cfg.meter_filled as f32 / 12., |state| state.progress);
        let id = ui
            .id()
            .with(("hero_meter", cfg.build.map(|b| b.meter_id())));
        let bar_y = top_y + 38.0;
        let bar_h = 8.0;
        let track_rect =
            Rect::from_min_size(Pos2::new(meter_left, bar_y), Vec2::new(meter_w, bar_h));
        let color = if ready {
            theme::verify_pass()
        } else {
            theme::engrave()
        };
        paint_meter(
            ui,
            track_rect,
            id,
            target,
            color,
            true,
            cfg.build.is_some_and(|b| !b.measured()),
        );
        let caption = cfg.build.map(|b| b.percent());
        p.text(
            Pos2::new(right_x, bar_y + 22.0),
            Align2::RIGHT_TOP,
            caption.as_deref().unwrap_or(cfg.meter_caption),
            FontId::proportional(13.0),
            if ready {
                theme::verify_pass()
            } else {
                theme::graphite()
            },
        );
    }
}

// =============================================================================
// Clean Breathing Spacer (replaces industrial knurled metal divider)
// =============================================================================

pub fn knurled_divider(ui: &mut Ui) {
    ui.add_space(4.0);
}

// =============================================================================
// Minimal Porcelain Status Footer
// =============================================================================

pub const DISCLAIMER_COPY: &str = "HIGH RISK. PROCEED AT YOUR OWN RISK. THIS MOD CAN POTENTIALLY BRICK YOUR CAMERA. THE AUTHOR IS NOT RESPONSIBLE. NO SUPPORT. 100% AI-GENERATED.";

pub fn disclaimer_banner(ui: &mut Ui) {
    Frame::new()
        .fill(theme::DISCLAIMER_BANNER)
        .stroke(Stroke::new(1.5_f32, theme::DISCLAIMER_BORDER))
        .corner_radius(egui::CornerRadius::same(8))
        .inner_margin(Margin::symmetric(12, 8))
        .show(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.add(
                egui::Label::new(
                    RichText::new(t(DISCLAIMER_COPY))
                        .font(FontId::new(15.0, theme::bold()))
                        .color(theme::DISCLAIMER_TEXT),
                )
                .wrap(),
            );
        });
}

/// White semibold text on red. Only for actions that change the camera.
pub fn red_box(ui: &mut Ui, texts: &[String]) {
    warning_box(
        ui,
        texts,
        theme::DISCLAIMER_BANNER,
        theme::DISCLAIMER_BORDER,
        theme::DISCLAIMER_TEXT,
    );
}

/// Dark text on amber, for losing files on a card. It must not look like the
/// red firmware warning.
pub fn amber_box(ui: &mut Ui, texts: &[String]) {
    let tone = theme::StatusTone::Warn;
    warning_box(ui, texts, tone.bg(), tone.fg(), tone.fg());
}

fn warning_box(
    ui: &mut Ui,
    texts: &[String],
    fill: egui::Color32,
    border: egui::Color32,
    text_color: egui::Color32,
) {
    Frame::new()
        .fill(fill)
        .stroke(Stroke::new(2.0_f32, border))
        .corner_radius(theme::radius_bubble())
        .inner_margin(Margin::symmetric(16, 14))
        .show(ui, |ui| {
            ui.set_width(ui.available_width());
            for text in texts {
                ui.add(
                    egui::Label::new(
                        RichText::new(text)
                            .font(FontId::new(17.0, theme::bold()))
                            .color(text_color),
                    )
                    .wrap(),
                );
            }
        });
}

/// Remember where a button was drawn, so that `--check-window` can point at it
/// in the pictures of the installation guide.
fn note_button(ui: &Ui, label: &str, resp: &Response) {
    let id = Id::new(("button", label));
    ui.ctx().data_mut(|d| d.insert_temp(id, resp.rect));
}

pub fn baseplate_footer(ui: &mut Ui, version: &str, shortcuts: &str) {
    let w = ui.available_width();
    let (rect, _) = ui.allocate_exact_size(Vec2::new(w, theme::BASEPLATE_HEIGHT), Sense::hover());
    let p = ui.painter();

    p.rect_filled(rect, 0.0, theme::body());
    p.line_segment(
        [
            Pos2::new(rect.left(), rect.top()),
            Pos2::new(rect.right(), rect.top()),
        ],
        Stroke::new(1.0_f32, theme::hair()),
    );

    // Subtle terracotta status dot + clean metadata
    p.circle_filled(
        Pos2::new(rect.left() + 20.0, rect.center().y),
        3.2,
        theme::terracotta(),
    );

    let serial = format!("zf-mods {version}  ·  Nikon Zf C 3.01");
    p.text(
        Pos2::new(rect.left() + 32.0, rect.center().y),
        Align2::LEFT_CENTER,
        serial,
        FontId::proportional(12.5),
        theme::graphite(),
    );

    if !shortcuts.is_empty() {
        p.text(
            Pos2::new(rect.right() - 20.0, rect.center().y),
            Align2::RIGHT_CENTER,
            shortcuts,
            FontId::monospace(12.0),
            theme::graphite(),
        );
    }
}

// =============================================================================
// Porcelain Deck Cards, Soft Bubbles, Hairlines, Pills & Switches
// =============================================================================

/// Crisp white Porcelain Deck card (`#FFFFFF`, 18pt radius, 1pt warm hairline, gentle lift).
/// Discipline: NEVER nest `flat_panel` inside another `flat_panel`.
pub fn flat_panel<R>(ui: &mut Ui, add_contents: impl FnOnce(&mut Ui) -> R) -> R {
    Frame::new()
        .fill(theme::panel())
        .stroke(Stroke::new(1.0_f32, theme::hair_strong()))
        .corner_radius(theme::radius_panel())
        .shadow(Shadow {
            offset: [0, 3],
            blur: 10,
            spread: 0,
            color: theme::card_shadow(),
        })
        .inner_margin(Margin::same(16))
        .show(ui, add_contents)
        .inner
}

/// Borderless warm porcelain bubble (`#ECEAE5`, 14pt radius) for calm aide notes & summaries.
pub fn soft_bubble<R>(ui: &mut Ui, add_contents: impl FnOnce(&mut Ui) -> R) -> R {
    Frame::new()
        .fill(theme::bubble())
        .stroke(Stroke::NONE)
        .corner_radius(theme::radius_bubble())
        .inner_margin(Margin::symmetric(16, 12))
        .show(ui, add_contents)
        .inner
}

pub fn hairline_sep(ui: &mut Ui) {
    let w = ui.available_width();
    let (rect, _) = ui.allocate_exact_size(Vec2::new(w, 10.0), Sense::hover());
    ui.painter().line_segment(
        [
            Pos2::new(rect.left(), rect.center().y),
            Pos2::new(rect.right(), rect.center().y),
        ],
        Stroke::new(1.0_f32, theme::hair()),
    );
}

pub fn section_header(
    ui: &mut Ui,
    index: &str,
    title: &str,
    right_badge: Option<(&str, StatusTone)>,
) {
    ui.horizontal(|ui| {
        if !index.is_empty() {
            Frame::new()
                .fill(theme::panel_hover())
                .corner_radius(8)
                .inner_margin(Margin::symmetric(7, 2))
                .show(ui, |ui| {
                    ui.label(
                        RichText::new(index)
                            .font(FontId::monospace(12.0))
                            .color(theme::graphite()),
                    );
                });
        }
        ui.label(
            RichText::new(title)
                .font(theme::font_title())
                .color(theme::engrave()),
        );
        if let Some((badge, tone)) = right_badge {
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                status_pill(ui, badge, tone);
            });
        }
    });
    hairline_sep(ui);
}

pub fn status_pill(ui: &mut Ui, text: &str, tone: StatusTone) {
    let text_style: egui::WidgetText = RichText::new(text)
        .font(theme::font_tag())
        .color(tone.fg())
        .into();
    let galley = text_style.into_galley(
        ui,
        Some(egui::TextWrapMode::Truncate),
        (ui.max_rect().width() - 16.).max(0.),
        egui::TextStyle::Small,
    );
    let (rect, response) =
        ui.allocate_exact_size(galley.size() + Vec2::new(16., 8.), Sense::hover());
    if galley.elided {
        response.on_hover_text(text);
    }
    ui.painter()
        .rect_filled(rect, theme::radius_tag(), tone.bg());
    ui.painter().rect_stroke(
        rect,
        theme::radius_tag(),
        Stroke::new(1_f32, tone.border()),
        StrokeKind::Inside,
    );
    ui.painter()
        .galley(rect.min + Vec2::new(8., 4.), galley, tone.fg());
}

fn pressure(resp: &Response, enabled: bool) -> f32 {
    motion::switch(
        &resp.ctx,
        resp.id.with("press"),
        enabled && resp.is_pointer_button_down_on(),
        motion::PRESS,
    )
}

fn hover(resp: &Response, enabled: bool) -> f32 {
    motion::switch(
        &resp.ctx,
        resp.id.with("hover"),
        enabled && resp.hovered(),
        motion::TOUCH,
    )
}

/// Retain native response semantics including keyboard focus and accessibility.
pub fn feedback(ui: &Ui, resp: &Response) {
    let strength = hover(resp, resp.enabled()) * 0.06 + pressure(resp, resp.enabled()) * 0.11;
    if strength > 0. {
        ui.painter().rect_filled(
            resp.rect,
            theme::radius_button(),
            theme::with_alpha(theme::engrave(), strength),
        );
    }
}

pub fn checkbox(ui: &mut Ui, value: &mut bool, label: RichText, enabled: bool) {
    let resp = ui.add_enabled(enabled, egui::Checkbox::new(value, label));
    feedback(ui, &resp);
}

pub fn popup(ui: &mut Ui) {
    let t = motion::arrival(ui, ui.id().with("popover"), motion::TOUCH);
    ui.multiply_opacity(0.65 + 0.35 * t);
}

pub fn menu_action(ui: &mut Ui, label: &str) -> Response {
    let resp = ui.button(label);
    feedback(ui, &resp);
    resp
}

pub fn disclosure(ui: &mut Ui, key: &str, label: &str, body: impl FnOnce(&mut Ui)) {
    let id = ui.id().with(key);
    let mut open = ui.ctx().data(|d| d.get_temp::<bool>(id).unwrap_or(false));
    let marker = if open { "▼" } else { "▶" };
    if chip_button(ui, &format!("{marker}  {label}"), open).clicked() {
        open = !open;
        ui.ctx().data_mut(|d| d.insert_temp(id, open));
    }
    motion::reveal(ui, id, open, motion::SHEET, |ui| {
        if !open {
            ui.disable();
        }
        body(ui);
    });
}

fn counter(ui: &Ui, id: Id, rect: Rect, value: &str, font: FontId, color: Color32) {
    // Cross-dissolve the two actual readings, without inventing intermediate values.
    let last = ui.ctx().data_mut(|d| {
        let pair = d.get_temp_mut_or_insert_with(id, || (value.to_owned(), String::new()));
        if pair.0 != value {
            pair.1 = std::mem::replace(&mut pair.0, value.to_owned());
        }
        pair.1.clone()
    });
    let alpha = if last.is_empty() {
        1.
    } else {
        motion::arrival(ui, id.with(value), motion::NUMBER)
    };
    let p = ui.painter().with_clip_rect(rect);
    if alpha < 1. {
        p.text(
            rect.center(),
            Align2::CENTER_CENTER,
            last,
            font.clone(),
            theme::with_alpha(color, 1. - alpha),
        );
    }
    p.text(
        rect.center(),
        Align2::CENTER_CENTER,
        value,
        font,
        theme::with_alpha(color, alpha),
    );
}

fn focus_ring(ui: &Ui, response: &Response, label: &str) {
    response.widget_info(|| {
        egui::WidgetInfo::labeled(
            egui::WidgetType::Button,
            response.enabled() && response.sense.senses_click(),
            label,
        )
    });
    if response.has_focus() {
        ui.painter().rect_stroke(
            response.rect.expand(2.),
            theme::radius_button(),
            Stroke::new(2_f32, theme::verify_pass()),
            StrokeKind::Outside,
        );
    }
}

/// Clean Porcelain Deck capsule toggle switch with 60fps spring thumb glide.
pub fn machined_toggle(
    ui: &mut Ui,
    id_salt: &str,
    label: &str,
    active: &mut bool,
    locked: bool,
) -> bool {
    let size = Vec2::new(50.0, 28.0);
    let sense = if locked {
        Sense::hover()
    } else {
        Sense::click()
    };
    let (rect, mut resp) = ui.allocate_exact_size(size, sense);
    if !locked {
        resp = resp.on_hover_cursor(CursorIcon::PointingHand);
    }

    let mut changed = false;
    if !locked && resp.clicked() {
        *active = !*active;
        changed = true;
    }

    let id = ui.id().with(("porcelain_toggle", id_salt));
    let on_t = motion::switch(ui.ctx(), id.with("on"), *active, motion::SELECT);
    let touch = pressure(&resp, !locked);

    let p = ui.painter();
    let track_r = rect.height() * 0.5;
    let track_col = if locked {
        theme::tint_pass()
    } else {
        theme::lerp_color(theme::ghost(), theme::engrave(), on_t)
    };
    p.rect_filled(rect, track_r, track_col);

    if locked {
        p.rect_stroke(
            rect,
            track_r,
            Stroke::new(1.0_f32, theme::verify_pass()),
            StrokeKind::Inside,
        );
    }

    let thumb_r = track_r - 3.5 - touch * 0.65;
    let left_cx = rect.left() + track_r;
    let right_cx = rect.right() - track_r;
    let thumb_cx = left_cx + (right_cx - left_cx) * on_t;
    let thumb_col = if locked {
        theme::verify_pass()
    } else {
        theme::panel()
    };
    p.circle_filled(Pos2::new(thumb_cx, rect.center().y), thumb_r, thumb_col);

    focus_ring(ui, &resp, label);
    changed
}

/// Porcelain Deck Primary Solid Ink Capsule CTA (`#111111` fill, `#FFFFFF` label, full capsule).
pub fn primary_shutter_cta(ui: &mut Ui, label: &str, enabled: bool) -> Response {
    let text_col = if enabled {
        theme::yellow_ink()
    } else {
        theme::graphite_dim()
    };
    let galley = ui
        .painter()
        .layout_no_wrap(label.to_string(), theme::font_cta(), text_col);
    let btn_w = (galley.size().x + 48.0).max(220.0);

    let (rect, mut resp) = ui.allocate_exact_size(
        Vec2::new(btn_w, theme::CTA_HEIGHT),
        if enabled {
            Sense::click()
        } else {
            Sense::hover()
        },
    );
    if enabled {
        resp = resp.on_hover_cursor(CursorIcon::PointingHand);
    }

    let press_t = pressure(&resp, enabled);
    let hover_t = hover(&resp, enabled);
    let draw_rect = rect.shrink(press_t * 0.8);
    let radius = draw_rect.height() * 0.5;
    let fill = if !enabled {
        theme::panel_hover()
    } else {
        theme::lerp_color(theme::yellow(), theme::yellow_hover(), hover_t)
    };

    ui.painter().rect_filled(draw_rect, radius, fill);
    if !enabled {
        ui.painter().rect_stroke(
            draw_rect,
            radius,
            Stroke::new(1.0_f32, theme::hair_strong()),
            StrokeKind::Inside,
        );
    }
    ui.painter().galley(
        Pos2::new(
            draw_rect.center().x - galley.size().x * 0.5,
            draw_rect.center().y - galley.size().y * 0.5,
        ),
        galley,
        text_col,
    );
    focus_ring(ui, &resp, label);
    note_button(ui, label, &resp);
    resp
}

/// Outlined Porcelain Capsule Hold-to-Confirm SD Write Button (sweeps with `#111111` ink on hold).
pub fn hold_to_confirm_sd_button(
    ui: &mut Ui,
    id_salt: (bool, &std::path::Path),
    idle_label: &str,
    holding_label: &str,
    enabled: bool,
    running: bool,
) -> bool {
    let id = ui.id().with(("hold_sd_btn", id_salt));
    let probe_text = fill("Hold 0.9s · {}", &[&idle_label]);
    let probe_galley =
        ui.painter()
            .layout_no_wrap(probe_text.clone(), theme::font_button(), theme::engrave());
    let btn_w = (probe_galley.size().x + 40.0).max(230.0);

    let (rect, mut resp) = ui.allocate_exact_size(
        Vec2::new(btn_w, theme::CTA_HEIGHT),
        if enabled && !running {
            Sense::click_and_drag()
        } else {
            Sense::hover()
        },
    );
    if enabled && !running {
        resp = resp.on_hover_cursor(CursorIcon::PointingHand);
    }

    let is_held = enabled
        && !running
        && ui.input(|i| i.focused)
        && ((resp.is_pointer_button_down_on() && resp.contains_pointer())
            || (resp.has_focus() && ui.input(|i| i.key_down(egui::Key::Space))));
    let sample = motion::sample_hold_to_confirm(ui.ctx(), id, is_held);
    let press_t = motion::switch(ui.ctx(), id.with("press"), is_held, motion::HOLD);
    let hover_t = hover(&resp, enabled && !running);
    let draw_rect = rect.shrink(press_t * 0.8);
    let radius = draw_rect.height() * 0.5;

    let active_text = if running {
        holding_label.to_owned()
    } else if is_held {
        format!(
            "{}  {:>3.0}%",
            t("Hold to confirm"),
            (sample.fill * 100.).floor()
        )
    } else {
        probe_text
    };

    let p = ui.painter();
    if !enabled || running {
        p.rect_filled(draw_rect, radius, theme::panel_hover());
        p.rect_stroke(
            draw_rect,
            radius,
            Stroke::new(1.0_f32, theme::hair()),
            StrokeKind::Inside,
        );
        let g = p.layout_no_wrap(active_text, theme::font_button(), theme::graphite_dim());
        p.galley(
            Pos2::new(
                draw_rect.center().x - g.size().x * 0.5,
                draw_rect.center().y - g.size().y * 0.5,
            ),
            g,
            theme::graphite_dim(),
        );
    } else {
        let base_fill = theme::lerp_color(theme::panel(), theme::panel_hover(), hover_t);
        p.rect_filled(draw_rect, radius, base_fill);

        let fill_w = draw_rect.width() * sample.fill;
        let split_x = draw_rect.left() + fill_w;
        if fill_w > 0.5 {
            let fill_rect =
                Rect::from_min_max(draw_rect.min, Pos2::new(split_x, draw_rect.bottom()));
            p.with_clip_rect(fill_rect)
                .rect_filled(draw_rect, radius, theme::engrave());
        }

        let border_col =
            theme::lerp_color(theme::hair_strong(), theme::engrave(), hover_t.max(press_t));
        p.rect_stroke(
            draw_rect,
            radius,
            Stroke::new(1.0_f32, border_col),
            StrokeKind::Inside,
        );

        let g_ink = p.layout_no_wrap(active_text.clone(), theme::font_button(), theme::engrave());
        let g_inv = p.layout_no_wrap(active_text, theme::font_button(), theme::yellow_ink());
        let text_pos = Pos2::new(
            draw_rect.center().x - g_ink.size().x * 0.5,
            draw_rect.center().y - g_ink.size().y * 0.5,
        );
        if split_x < draw_rect.right() {
            let right_clip = Rect::from_min_max(Pos2::new(split_x, draw_rect.top()), draw_rect.max);
            p.with_clip_rect(right_clip)
                .galley(text_pos, g_ink, theme::engrave());
        }
        if fill_w > 0.5 {
            let left_clip =
                Rect::from_min_max(draw_rect.min, Pos2::new(split_x, draw_rect.bottom()));
            p.with_clip_rect(left_clip)
                .galley(text_pos, g_inv, theme::yellow_ink());
        }
    }

    focus_ring(ui, &resp, idle_label);
    sample.fired_this_frame
}

/// Porcelain Deck Outlined White Capsule Pill (paired with solid Ink CTA).
/// The outlined half of a button pair, as tall as the solid main button.
pub fn outline_cta(ui: &mut Ui, label: &str, enabled: bool) -> Response {
    outlined(ui, label, enabled, theme::CTA_HEIGHT, 22.)
}

pub fn secondary_button(ui: &mut Ui, label: &str, enabled: bool) -> Response {
    outlined(ui, label, enabled, theme::BUTTON_HEIGHT, 12.)
}

/// Dialog surface with the padding and radius of a card.
pub fn dialog<R>(
    ctx: &egui::Context,
    id: Id,
    width: f32,
    body: impl FnOnce(&mut Ui) -> R,
) -> egui::ModalResponse<R> {
    egui::Modal::new(id)
        .frame(
            Frame::new()
                .fill(theme::panel())
                .stroke(Stroke::new(1.0_f32, theme::hair_strong()))
                .corner_radius(22)
                .inner_margin(Margin::same(24)),
        )
        .show(ctx, |ui| {
            ui.set_width(width);
            ui.spacing_mut().item_spacing.y = 12.;
            body(ui)
        })
}

fn outlined(ui: &mut Ui, label: &str, enabled: bool, height: f32, side: f32) -> Response {
    let padding = std::mem::replace(&mut ui.spacing_mut().button_padding.x, side);
    let text_col = if enabled {
        theme::engrave()
    } else {
        theme::graphite_dim()
    };
    let btn = egui::Button::new(
        RichText::new(label)
            .font(theme::font_button())
            .color(text_col),
    )
    .wrap_mode(egui::TextWrapMode::Extend)
    .min_size(Vec2::new(0.0, height))
    .fill(if enabled {
        theme::panel()
    } else {
        theme::panel_hover()
    })
    .stroke(Stroke::new(
        1.0_f32,
        if enabled {
            theme::hair_strong()
        } else {
            theme::hair()
        },
    ))
    .corner_radius(theme::radius_button());
    let resp = ui.add_enabled(enabled, btn);
    ui.spacing_mut().button_padding.x = padding;
    feedback(ui, &resp);
    note_button(ui, label, &resp);
    if enabled {
        resp.on_hover_cursor(CursorIcon::PointingHand)
    } else {
        resp
    }
}

pub fn chip_button(ui: &mut Ui, label: &str, selected: bool) -> Response {
    let amount = motion::switch(
        ui.ctx(),
        ui.next_auto_id().with("chip"),
        selected,
        motion::SELECT,
    );
    let fill = theme::lerp_color(theme::panel(), theme::tint_pass(), amount);
    let stroke_col = theme::lerp_color(theme::hair_strong(), theme::verify_pass(), amount);
    let fg = theme::lerp_color(theme::graphite(), theme::engrave(), amount);
    let btn = egui::Button::new(
        RichText::new(label)
            .font(FontId::proportional(13.5))
            .color(fg),
    )
    .wrap_mode(egui::TextWrapMode::Extend)
    .min_size(Vec2::new(0.0, theme::CHIP_HEIGHT))
    .fill(fill)
    .stroke(Stroke::new(1.0_f32, stroke_col))
    .corner_radius(theme::radius_button());
    let resp = ui.add(btn).on_hover_cursor(CursorIcon::PointingHand);
    feedback(ui, &resp);
    note_button(ui, label, &resp);
    resp
}

/// Locked `03.01.XX` (`01..=99`) Nikon Zf C 3.01 Updatable Version Selector.
pub fn locked_patch_selector(ui: &mut Ui, patch: &mut u8) -> bool {
    *patch = (*patch).clamp(1, 99);
    let mut changed = false;

    ui.horizontal_wrapped(|ui| {
        ui.spacing_mut().item_spacing.x = 6.0;

        Frame::new()
            .fill(theme::body())
            .stroke(Stroke::new(1.0_f32, theme::hair_strong()))
            .corner_radius(theme::radius_button())
            .inner_margin(Margin::symmetric(12, 4))
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.spacing_mut().item_spacing.x = 6.0;
                    ui.label(
                        RichText::new("03.01.")
                            .font(FontId::monospace(15.5))
                            .color(theme::graphite()),
                    )
                    .on_hover_text(t(
                        "Locked to C 3.01 (03.01) so all sibling camera modules stay matched",
                    ));

                    if chip_button(ui, " - ", false).clicked() && *patch > 1 {
                        *patch -= 1;
                        changed = true;
                    }

                    let (cell, resp) = ui.allocate_exact_size(Vec2::new(26., 24.), Sense::hover());
                    let value = format!("{:02}", *patch);
                    counter(
                        ui,
                        resp.id,
                        cell,
                        &value,
                        FontId::monospace(17.),
                        theme::engrave(),
                    );
                    resp.widget_info(|| {
                        egui::WidgetInfo::labeled(egui::WidgetType::Label, true, &value)
                    });

                    if chip_button(ui, " + ", false).clicked() && *patch < 99 {
                        *patch += 1;
                        changed = true;
                    }
                });
            });

        ui.add_space(4.0);
        for &(p, lbl) in &[(2u8, t(".02 (Default)")), (3u8, ".03"), (4u8, ".04")] {
            if chip_button(ui, lbl, *patch == p).clicked() && *patch != p {
                *patch = p;
                changed = true;
            }
        }
    });

    changed
}

pub fn build_bar(ui: &mut Ui, state: &crate::app::BuildState) {
    let rect = meter_rect(ui, 12.);
    let id = ui.id().with(("build", state.meter_id()));
    paint_meter(
        ui,
        rect,
        id,
        state.progress,
        theme::engrave(),
        true,
        !state.measured(),
    );
}

/// Compact inline key-value row with monospaced value (no nested frames).
pub fn kv_row(ui: &mut Ui, key: &str, val: &str, val_color: Color32) {
    ui.horizontal_wrapped(|ui| {
        ui.label(
            RichText::new(format!("{key}:"))
                .font(theme::font_mono_sm())
                .color(theme::graphite()),
        );
        ui.label(
            RichText::new(val)
                .font(theme::font_mono_sm())
                .color(val_color),
        );
    });
}

// =============================================================================
// Full Studio Shell Widgets (v0.5.4)
// =============================================================================

/// Compact 34pt circular Porcelain Deck studio medallion for the top Studio Header.
pub fn studio_emblem_compact(ui: &mut Ui) {
    let size = Vec2::splat(34.0);
    let (rect, _) = ui.allocate_exact_size(size, Sense::hover());
    let p = ui.painter();
    let c = rect.center();
    let r = rect.width() * 0.5;
    p.circle_filled(c, r, theme::panel());
    p.circle_stroke(c, r, Stroke::new(1.0_f32, theme::hair_strong()));
    p.circle_filled(Pos2::new(c.x + 5.0, c.y - 4.5), 6.0, theme::terracotta());
    p.text(
        Pos2::new(c.x - 1.0, c.y + 0.5),
        Align2::CENTER_CENTER,
        "Zf",
        FontId::proportional(14.5),
        theme::engrave(),
    );
}

/// Interactive step pill for the top 3-step Studio Stepper Bar.
pub fn studio_stepper_pill(
    ui: &mut Ui,
    id_salt: &str,
    step_num: &str,
    title: &str,
    sub_badge: &str,
    active: bool,
    completed: bool,
) -> Response {
    let (bg, border, num_bg, num_fg, title_fg, sub_fg) = if active {
        (
            theme::engrave(),
            theme::engrave(),
            theme::verify_fail(),
            theme::yellow_ink(),
            theme::yellow_ink(),
            theme::with_alpha(theme::yellow_ink(), 0.78),
        )
    } else if completed {
        (
            theme::panel(),
            theme::hair_strong(),
            theme::tint_pass(),
            theme::verify_pass(),
            theme::engrave(),
            theme::graphite(),
        )
    } else {
        (
            theme::panel(),
            theme::hair(),
            theme::panel_hover(),
            theme::graphite(),
            theme::text(),
            theme::graphite(),
        )
    };

    let title_galley =
        ui.painter()
            .layout_no_wrap(title.to_string(), FontId::proportional(13.5), title_fg);
    let h = 36.0;
    // Reserve the widest reading for both the pill and its clipped counter.
    let badge_width = |text: &str| {
        ui.painter()
            .layout_no_wrap(text.into(), FontId::monospace(11.5), sub_fg)
            .size()
            .x
    };
    let (reserve, w) = if sub_badge.is_empty() {
        (0., 50. + title_galley.size().x)
    } else {
        let reserve = if sub_badge.contains('/') && sub_badge.len() > 3 {
            badge_width("000/000")
        } else {
            badge_width(t("Stock")).max(badge_width("7/7"))
        }
        .max(badge_width(sub_badge))
        .max(24.);
        (reserve, 62. + title_galley.size().x + reserve)
    };
    let (rect, mut resp) = ui.allocate_exact_size(Vec2::new(w, h), Sense::click());
    resp = resp.on_hover_cursor(CursorIcon::PointingHand);

    let emphasis = motion::switch(ui.ctx(), Id::new(("step", id_salt)), active, motion::SELECT);
    let touch = hover(&resp, !active).max(pressure(&resp, !active));
    let fill = if active {
        bg
    } else {
        theme::lerp_color(bg, theme::panel_hover(), touch)
    };

    let p = ui.painter();
    let r = h * 0.5;
    p.rect_filled(rect, r, fill);
    p.rect_stroke(rect, r, Stroke::new(1.0_f32, border), StrokeKind::Inside);

    // Step number medallion
    let num_c = Pos2::new(rect.left() + 18.0, rect.center().y);
    p.circle_filled(num_c, 10.0, num_bg);
    if emphasis > 0. {
        let half = (rect.width() * 0.5 - 18.) * emphasis;
        let mid = Pos2::new(rect.center().x, rect.bottom() - 2.);
        p.line_segment(
            [mid - Vec2::X * half, mid + Vec2::X * half],
            Stroke::new(1.5_f32, theme::terracotta()),
        );
    }
    p.text(
        num_c,
        Align2::CENTER_CENTER,
        step_num,
        FontId::monospace(11.5),
        num_fg,
    );

    // Title + compact badge
    let tx = rect.left() + 36.0;
    p.galley(
        Pos2::new(tx, rect.center().y - title_galley.size().y * 0.5),
        title_galley,
        title_fg,
    );
    let badge = Rect::from_center_size(
        Pos2::new(rect.right() - 12. - reserve * 0.5, rect.center().y),
        Vec2::new(reserve, 22.),
    );
    if !sub_badge.is_empty() {
        counter(
            ui,
            Id::new(("badge", id_salt)),
            badge,
            sub_badge,
            FontId::monospace(11.5),
            sub_fg,
        );
    }

    focus_ring(ui, &resp, title);
    resp
}

/// Subtle horizontal connector between stepper pills.
pub fn stepper_connector(ui: &mut Ui) {
    let (rect, _) = ui.allocate_exact_size(Vec2::new(14.0, 36.0), Sense::hover());
    ui.painter().line_segment(
        [
            Pos2::new(rect.left() + 2.0, rect.center().y),
            Pos2::new(rect.right() - 2.0, rect.center().y),
        ],
        Stroke::new(1.2_f32, theme::hair_strong()),
    );
}

/// Compact Light / Dark theme pill button for the top Studio Header.
pub fn theme_toggle_compact(ui: &mut Ui, dark_mode: bool) -> bool {
    let label = if dark_mode { t("Light") } else { t("Dark") };
    let (rect, mut resp) = ui.allocate_exact_size(Vec2::new(72.0, 32.0), Sense::click());
    resp = resp.on_hover_cursor(CursorIcon::PointingHand);
    let fill = theme::lerp_color(
        theme::panel(),
        theme::panel_hover(),
        hover(&resp, true).max(pressure(&resp, true)),
    );
    let p = ui.painter();
    p.rect_filled(rect, 16.0, fill);
    p.rect_stroke(
        rect,
        16.0,
        Stroke::new(1.0_f32, theme::hair_strong()),
        StrokeKind::Inside,
    );
    let fg = theme::engrave();
    let ic = Pos2::new(rect.left() + 16.0, rect.center().y);
    if dark_mode {
        // Sun icon -> switch to Light
        p.circle_stroke(ic, 3.3, Stroke::new(1.3_f32, fg));
        for i in 0..8 {
            let ang = (i as f32) * std::f32::consts::FRAC_PI_4;
            let (s, c) = ang.sin_cos();
            p.line_segment(
                [
                    Pos2::new(ic.x + c * 4.8, ic.y + s * 4.8),
                    Pos2::new(ic.x + c * 6.3, ic.y + s * 6.3),
                ],
                Stroke::new(1.1_f32, fg),
            );
        }
    } else {
        // Moon icon -> switch to Dark
        p.circle_filled(ic, 4.8, fg);
        p.circle_filled(Pos2::new(ic.x + 2.4, ic.y - 1.6), 4.0, fill);
    }
    p.text(
        Pos2::new(rect.left() + 28.0, rect.center().y),
        Align2::LEFT_CENTER,
        label,
        FontId::proportional(12.5),
        fg,
    );
    focus_ring(ui, &resp, label);
    resp.clicked()
}

/// Prominent 2-way Porcelain Segmented Control for Step 3 Install (`SAPP Flash` vs `Build FW`).
/// Returns `Some(true)` if user clicked SAPP Flash, `Some(false)` if user clicked Build FW.
pub fn install_mode_switcher(ui: &mut Ui, is_sapp: bool) -> Option<bool> {
    let w = ui.available_width().max(420.0);
    let h = 48.0;
    let (rect, _) = ui.allocate_exact_size(Vec2::new(w, h), Sense::hover());

    let p = ui.painter();
    let outer_r = 16.0;
    p.rect_filled(rect, outer_r, theme::panel_hover());
    p.rect_stroke(
        rect,
        outer_r,
        Stroke::new(1.0_f32, theme::hair_strong()),
        StrokeKind::Inside,
    );

    let pad = 4.0;
    let half_w = (rect.width() - pad * 2.0) * 0.5;
    let inner_h = rect.height() - pad * 2.0;
    let left_rect = Rect::from_min_size(
        Pos2::new(rect.left() + pad, rect.top() + pad),
        Vec2::new(half_w, inner_h),
    );
    let right_rect = Rect::from_min_size(
        Pos2::new(left_rect.right(), rect.top() + pad),
        Vec2::new(half_w, inner_h),
    );

    let left_resp = ui
        .interact(left_rect, ui.id().with("install_sw_sapp"), Sense::click())
        .on_hover_cursor(CursorIcon::PointingHand);
    let right_resp = ui
        .interact(right_rect, ui.id().with("install_sw_build"), Sense::click())
        .on_hover_cursor(CursorIcon::PointingHand);

    let slide_t = motion::switch(
        ui.ctx(),
        Id::new("install_sw_slide"),
        !is_sapp,
        motion::SELECT,
    );
    for (response, region) in [(&left_resp, left_rect), (&right_resp, right_rect)] {
        let ink = hover(response, true).max(pressure(response, true));
        p.rect_filled(region, 12., theme::with_alpha(theme::panel(), ink * 0.56));
    }
    let pill_x =
        left_rect.left() + (right_rect.left() - left_rect.left()) * slide_t.clamp(0.0, 1.0);
    let active_pill = Rect::from_min_size(
        Pos2::new(pill_x, left_rect.top()),
        Vec2::new(half_w, inner_h),
    );
    p.rect_filled(active_pill, 12.0, theme::panel());
    p.rect_stroke(
        active_pill,
        12.0,
        Stroke::new(1.2_f32, theme::engrave()),
        StrokeKind::Inside,
    );

    // Left segment: SAPP Flash (USB · Keyless)
    let l_fg = theme::lerp_color(theme::engrave(), theme::graphite(), slide_t);
    p.circle_filled(
        Pos2::new(left_rect.left() + 18.0, left_rect.center().y),
        4.0,
        theme::lerp_color(theme::terracotta(), theme::graphite_dim(), slide_t),
    );
    p.text(
        Pos2::new(left_rect.left() + 30.0, left_rect.center().y - 7.5),
        Align2::LEFT_CENTER,
        t("USB SAPP Flash"),
        FontId::proportional(13.5),
        l_fg,
    );
    p.text(
        Pos2::new(left_rect.left() + 30.0, left_rect.center().y + 8.0),
        Align2::LEFT_CENTER,
        t("Direct USB write with 128 MiB backup"),
        FontId::proportional(11.5),
        theme::graphite(),
    );

    // Right segment: Build FW (SD Card · Key)
    let r_fg = theme::lerp_color(theme::graphite(), theme::engrave(), slide_t);
    p.circle_filled(
        Pos2::new(right_rect.left() + 18.0, right_rect.center().y),
        4.0,
        theme::lerp_color(theme::graphite_dim(), theme::terracotta(), slide_t),
    );
    p.text(
        Pos2::new(right_rect.left() + 30.0, right_rect.center().y - 7.5),
        Align2::LEFT_CENTER,
        t("SD Card FW Build"),
        FontId::proportional(13.5),
        r_fg,
    );
    p.text(
        Pos2::new(right_rect.left() + 30.0, right_rect.center().y + 8.0),
        Align2::LEFT_CENTER,
        t("Updatable Z_f_0301.bin · Nikon key required"),
        FontId::proportional(11.5),
        theme::graphite(),
    );

    focus_ring(ui, &left_resp, t("USB SAPP Flash"));
    focus_ring(ui, &right_resp, t("SD Card FW Build"));
    if left_resp.clicked() && !is_sapp {
        Some(true)
    } else if right_resp.clicked() && is_sapp {
        Some(false)
    } else {
        None
    }
}

/// Compact W2 cave utilization meter for the right-side Inspector Rail.
pub fn w2_capacity_meter(ui: &mut Ui, w2_end: u64, w2_stock_end: u64, w2_limit: u64) {
    let total = w2_limit.saturating_sub(w2_stock_end).max(1);
    let used = w2_end.saturating_sub(w2_stock_end).min(total);
    let frac = (used as f32 / total as f32).clamp(0.0, 1.0);

    ui.horizontal(|ui| {
        ui.strong(t("Code-cave capacity"));
        ui.monospace(format!("{:.1}%", 100. * frac));
    });
    let color = if frac >= 0.99 {
        theme::engrave()
    } else {
        theme::verify_pass()
    };
    let rect = meter_rect(ui, 12.);
    paint_meter(
        ui,
        rect,
        ui.id().with("inspector_w2_bar"),
        frac,
        color,
        true,
        false,
    );
}

fn meter_rect(ui: &mut Ui, h: f32) -> Rect {
    ui.allocate_exact_size(Vec2::new(ui.available_width().max(0.), h), Sense::hover())
        .0
}

pub fn stage_progress_bar(
    ui: &mut Ui,
    id_salt: impl std::hash::Hash,
    progress: f32,
    running: bool,
    measured: bool,
    failed: bool,
    warn: bool,
) {
    let rect = meter_rect(ui, 10.);
    let id = ui.id().with(("stage_bar", id_salt));
    let color = if failed {
        theme::verify_fail()
    } else if warn {
        theme::verify_warn()
    } else {
        theme::verify_pass()
    };
    paint_meter(ui, rect, id, progress, color, running, running && !measured);
}

fn paint_meter(
    ui: &Ui,
    rect: Rect,
    id: Id,
    progress: f32,
    color: Color32,
    animate: bool,
    waiting: bool,
) {
    let h = rect.height();
    let r = h * 0.5;
    let p = ui.painter();
    p.rect_filled(rect, r, theme::panel_hover());
    if h > 8. {
        p.rect_stroke(
            rect,
            r,
            Stroke::new(1.0_f32, theme::hair_strong()),
            StrokeKind::Inside,
        );
    }
    let target = progress.clamp(0., 1.);
    let smooth = if animate {
        motion::follow(ui.ctx(), id, target, motion::METER).clamp(0., target)
    } else {
        target
    };
    let fill_w = rect.width() * smooth;
    if fill_w > 0.5 {
        p.rect_filled(
            Rect::from_min_size(rect.min, Vec2::new(fill_w, h)),
            r,
            color,
        );
        if animate && smooth < 0.995 && fill_w >= 9. {
            p.circle_filled(
                Pos2::new(
                    (rect.left() + fill_w - 3.5).clamp(rect.left() + 4.5, rect.right() - 4.5),
                    rect.center().y,
                ),
                3.2,
                theme::terracotta(),
            );
        }
    }
    if waiting && !motion::reduce_motion_enabled(ui.ctx()) {
        let track_left = if fill_w > 6. {
            (rect.left() + fill_w + 2.).min(rect.right())
        } else {
            rect.left()
        };
        let avail = (rect.right() - track_left).max(0.);
        if avail >= 18. {
            let time = ui.input(|i| i.time);
            let period = 0.8;
            ui.ctx()
                .request_repaint_after(std::time::Duration::from_secs_f64(
                    period - time.rem_euclid(period),
                ));
            let right = (time / period) as u64 % 2 == 1;
            let ease = motion::switch(ui.ctx(), id.with("waiting"), right, motion::SHEET);
            let pulse_w = (avail * 0.28).clamp(16., 96.).min(avail);
            let left = track_left + ease * (avail - pulse_w);
            p.rect_filled(
                Rect::from_min_size(Pos2::new(left, rect.top() + 1.), Vec2::new(pulse_w, h - 2.)),
                (h - 2.) * 0.5,
                theme::with_alpha(theme::terracotta(), 0.72),
            );
        }
    }
}

pub fn transfer_bar(ui: &mut Ui, job: &crate::sapp_runner::SappBackgroundJob) {
    let stage = job.current_stage();
    stage_progress_bar(
        ui,
        ("transfer", job.started_at, job.phase_index),
        stage.progress,
        job.running && !stage.skipped && !stage.done,
        stage.measured,
        job.last_success == Some(false),
        job.is_writing_nor || job.unconfirmed() || (job.phase_index == 4 && !job.round2_passed),
    );
}

/// Draw a red arrow at a button, or a group of buttons, that was drawn in this pass. `above` keeps the
/// buttons beside it readable.
pub fn point_at(ctx: &egui::Context, labels: &[&str], above: bool) {
    let found = |label: &&str| ctx.data(|d| d.get_temp::<Rect>(Id::new(("button", *label))));
    let Some(rect) = labels.iter().filter_map(found).reduce(Rect::union) else {
        return;
    };
    let painter = ctx.layer_painter(egui::LayerId::new(
        egui::Order::Debug,
        Id::new("guide arrow"),
    ));
    let red = theme::DISCLAIMER_BANNER;
    let frame = rect.expand(5.);
    painter.rect_stroke(
        frame,
        frame.height() * 0.5,
        Stroke::new(4.0_f32, red),
        StrokeKind::Outside,
    );
    // Main buttons have free space on their right. Otherwise come from below.
    let from_right = !above
        && (frame.right() + 130. < ctx.screen_rect().right() - theme::INSPECTOR_RAIL_WIDTH
            || rect.center().y > ctx.screen_rect().bottom() - 190.);
    let tip = if from_right {
        Pos2::new(frame.right() + 8., rect.center().y)
    } else if above {
        Pos2::new(frame.right() - 36., frame.top() - 8.)
    } else {
        Pos2::new(rect.center().x, frame.bottom() + 8.)
    };
    // `along` runs away from the button, `across` is the width of the arrow.
    let at = |across: f32, along: f32| {
        if from_right {
            Pos2::new(tip.x + along, tip.y + across)
        } else {
            Pos2::new(tip.x + across, if above { tip.y - along } else { tip.y + along })
        }
    };
    let shape = [
        at(0., 0.),
        at(24., 32.),
        at(9., 32.),
        at(9., 100.),
        at(-9., 100.),
        at(-9., 32.),
        at(-24., 32.),
    ];
    // Two convex parts with one white outline.
    for (grow, color) in [(6.0_f32, theme::DISCLAIMER_TEXT), (0.0_f32, red)] {
        for part in [&[0, 1, 6][..], &[2, 3, 4, 5][..]] {
            painter.add(egui::Shape::convex_polygon(
                part.iter().map(|&i| shape[i]).collect(),
                color,
                Stroke::new(grow, color),
            ));
        }
    }
}
