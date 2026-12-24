pub mod locale;
use std::cell::Cell;

use eframe::egui::{self, Color32, CornerRadius, FontFamily, FontId, Shadow, Stroke, Visuals};

// =============================================================================
// Zf Firmware Studio — Porcelain Deck Design Tokens (Light & Dark)
// =============================================================================
// Every Color32 literal in crates/zf-repacker-gui lives exclusively in this file.
// Exact palettes from DESIGN.md (`porcelain-deck`):
//   Light: warm porcelain canvas (#F7F5F0), crisp white hairline cards (#FFFFFF),
//          soft porcelain wells (#EFEDE8), borderless aide bubbles (#ECEAE5),
//          solid ink capsule CTAs (#111111), pastel Sage/Butter/Mist tags.
//   Dark:  warm obsidian canvas (#161513), matte dark cards (#211F1C),
//          deep wells (#2E2C29), soft dark bubbles (#2B2926),
//          warm ivory capsule CTAs (#F4F2ED), muted Sage/Butter/Mist tags.
//   Shared accent: one restrained terracotta (#D9714E) live marker.

#[derive(Debug, Clone, Copy)]
pub struct Palette {
    pub body: Color32,
    pub panel: Color32,
    pub panel_hover: Color32,
    pub bubble: Color32,
    pub ghost: Color32,
    pub hair: Color32,
    pub hair_strong: Color32,

    pub engrave: Color32,
    pub text: Color32,
    pub graphite: Color32,
    pub graphite_dim: Color32,

    pub yellow: Color32,
    pub yellow_hover: Color32,
    pub yellow_ink: Color32,
    pub terracotta: Color32,

    pub verify_pass: Color32,
    pub tint_pass: Color32,
    pub verify_warn: Color32,
    pub tint_warn: Color32,
    pub verify_fail: Color32,
    pub tint_fail: Color32,
    pub mist_ink: Color32,
    pub tint_mist: Color32,

    pub card_shadow: Color32,
    pub window_shadow: Color32,
    pub popup_shadow: Color32,
}

pub const WRITE_BANNER: Color32 = Color32::from_rgb(167, 44, 34);
pub const DISCLAIMER_BANNER: Color32 = Color32::from_rgb(0xC6, 0x1E, 0x1E);
pub const DISCLAIMER_BORDER: Color32 = Color32::from_rgb(0x8A, 0x10, 0x10);
pub const DISCLAIMER_TEXT: Color32 = Color32::WHITE;

pub const LIGHT: Palette = Palette {
    body: Color32::from_rgb(0xF7, 0xF5, 0xF0),
    panel: Color32::from_rgb(0xFF, 0xFF, 0xFF),
    panel_hover: Color32::from_rgb(0xEF, 0xED, 0xE8),
    bubble: Color32::from_rgb(0xEC, 0xEA, 0xE5),
    ghost: Color32::from_rgb(0xE3, 0xE0, 0xDA),
    hair: Color32::from_rgb(0xE6, 0xE3, 0xDD),
    hair_strong: Color32::from_rgb(0xD4, 0xD0, 0xC8),

    engrave: Color32::from_rgb(0x11, 0x11, 0x11),
    text: Color32::from_rgb(0x2B, 0x2A, 0x27),
    graphite: Color32::from_rgb(0x62, 0x60, 0x5B),
    graphite_dim: Color32::from_rgb(0x74, 0x71, 0x6B),

    yellow: Color32::from_rgb(0x11, 0x11, 0x11),
    yellow_hover: Color32::from_rgb(0x2B, 0x2A, 0x27),
    yellow_ink: Color32::from_rgb(0xFF, 0xFF, 0xFF),
    terracotta: Color32::from_rgb(0xD9, 0x71, 0x4E),

    verify_pass: Color32::from_rgb(0x3F, 0x5A, 0x38),
    tint_pass: Color32::from_rgb(0xDC, 0xE5, 0xD4),
    verify_warn: Color32::from_rgb(0x7A, 0x5A, 0x12),
    tint_warn: Color32::from_rgb(0xF6, 0xE1, 0xA8),
    verify_fail: Color32::from_rgb(0x9B, 0x34, 0x20),
    tint_fail: Color32::from_rgb(0xF6, 0xDC, 0xD4),
    mist_ink: Color32::from_rgb(0x45, 0x4A, 0x6B),
    tint_mist: Color32::from_rgb(0xE1, 0xE2, 0xEC),

    card_shadow: Color32::from_rgba_premultiplied(1, 1, 1, 9),
    window_shadow: Color32::from_rgba_premultiplied(1, 1, 1, 12),
    popup_shadow: Color32::from_rgba_premultiplied(1, 1, 1, 16),
};

pub const DARK: Palette = Palette {
    body: Color32::from_rgb(0x16, 0x15, 0x13),
    panel: Color32::from_rgb(0x21, 0x1F, 0x1C),
    panel_hover: Color32::from_rgb(0x2E, 0x2C, 0x29),
    bubble: Color32::from_rgb(0x2B, 0x29, 0x26),
    ghost: Color32::from_rgb(0x3A, 0x37, 0x33),
    hair: Color32::from_rgb(0x30, 0x2D, 0x2A),
    hair_strong: Color32::from_rgb(0x3A, 0x37, 0x33),

    engrave: Color32::from_rgb(0xF4, 0xF2, 0xED),
    text: Color32::from_rgb(0xE2, 0xDF, 0xD8),
    graphite: Color32::from_rgb(0xAC, 0xA8, 0xA1),
    graphite_dim: Color32::from_rgb(0x8D, 0x89, 0x82),

    yellow: Color32::from_rgb(0xF4, 0xF2, 0xED),
    yellow_hover: Color32::from_rgb(0xE2, 0xDF, 0xD8),
    yellow_ink: Color32::from_rgb(0x16, 0x15, 0x13),
    terracotta: Color32::from_rgb(0xD9, 0x71, 0x4E),

    verify_pass: Color32::from_rgb(0xBF, 0xD3, 0xB5),
    tint_pass: Color32::from_rgb(0x2F, 0x3A, 0x2B),
    verify_warn: Color32::from_rgb(0xF1, 0xD5, 0x8A),
    tint_warn: Color32::from_rgb(0x4A, 0x3E, 0x1E),
    verify_fail: Color32::from_rgb(0xF2, 0xB5, 0xA7),
    tint_fail: Color32::from_rgb(0x4A, 0x27, 0x20),
    mist_ink: Color32::from_rgb(0xC5, 0xC8, 0xE0),
    tint_mist: Color32::from_rgb(0x2E, 0x30, 0x40),

    card_shadow: Color32::from_rgba_premultiplied(0, 0, 0, 38),
    window_shadow: Color32::from_rgba_premultiplied(0, 0, 0, 64),
    popup_shadow: Color32::from_rgba_premultiplied(0, 0, 0, 84),
};

thread_local! {
    // Only the window thread draws. Windows expands thread_local! to runtime storage.
    #[cfg_attr(windows, allow(clippy::missing_const_for_thread_local, reason = "already const in source"))]
    static DARK_MODE: Cell<bool> = const { Cell::new(false) };
}

pub fn is_dark() -> bool {
    DARK_MODE.get()
}

#[inline]
pub fn palette() -> &'static Palette {
    if is_dark() {
        &DARK
    } else {
        &LIGHT
    }
}

// Dynamic Semantic Token Accessors
pub fn body() -> Color32 {
    palette().body
}
pub fn panel() -> Color32 {
    palette().panel
}
pub fn panel_hover() -> Color32 {
    palette().panel_hover
}
pub fn bubble() -> Color32 {
    palette().bubble
}
pub fn ghost() -> Color32 {
    palette().ghost
}
pub fn hair() -> Color32 {
    palette().hair
}
pub fn hair_strong() -> Color32 {
    palette().hair_strong
}
pub fn engrave() -> Color32 {
    palette().engrave
}
pub fn text() -> Color32 {
    palette().text
}
pub fn graphite() -> Color32 {
    palette().graphite
}
pub fn graphite_dim() -> Color32 {
    palette().graphite_dim
}
pub fn yellow() -> Color32 {
    palette().yellow
}
pub fn yellow_hover() -> Color32 {
    palette().yellow_hover
}
pub fn yellow_ink() -> Color32 {
    palette().yellow_ink
}
pub fn terracotta() -> Color32 {
    palette().terracotta
}
pub fn verify_pass() -> Color32 {
    palette().verify_pass
}
pub fn tint_pass() -> Color32 {
    palette().tint_pass
}
pub fn verify_warn() -> Color32 {
    palette().verify_warn
}
pub fn verify_fail() -> Color32 {
    palette().verify_fail
}
pub fn mist_ink() -> Color32 {
    palette().mist_ink
}
pub fn tint_mist() -> Color32 {
    palette().tint_mist
}
pub fn card_shadow() -> Color32 {
    palette().card_shadow
}

// Porcelain Deck Radii
pub const RADIUS_PANEL: f32 = 18.0;
pub const RADIUS_BUBBLE: f32 = 14.0;
pub const RADIUS_BUTTON: f32 = 22.0;
pub const RADIUS_TAG: f32 = 11.0;

// Layout grid & generous breathing room
pub const SPACE_SM: f32 = 10.0;
pub const SPACE_LG: f32 = 20.0;
pub const INSPECTOR_RAIL_WIDTH: f32 = 304.0;
pub const BASEPLATE_HEIGHT: f32 = 36.0;
pub const CTA_HEIGHT: f32 = 46.0;
pub const BUTTON_HEIGHT: f32 = 38.0;
pub const CHIP_HEIGHT: f32 = 32.0;

pub fn radius_panel() -> CornerRadius {
    CornerRadius::same(RADIUS_PANEL as u8)
}

pub fn radius_bubble() -> CornerRadius {
    CornerRadius::same(RADIUS_BUBBLE as u8)
}

pub fn radius_button() -> CornerRadius {
    CornerRadius::same(RADIUS_BUTTON as u8)
}

pub fn radius_tag() -> CornerRadius {
    CornerRadius::same(RADIUS_TAG as u8)
}

/// Smoothly interpolate two design-token colors (`t` clamped to `0.0..=1.0`).
pub fn lerp_color(a: Color32, b: Color32, t: f32) -> Color32 {
    let u = t.clamp(0.0, 1.0);
    let mix = |x: u8, y: u8| -> u8 { (x as f32 + (y as f32 - x as f32) * u).round() as u8 };
    Color32::from_rgba_unmultiplied(
        mix(a.r(), b.r()),
        mix(a.g(), b.g()),
        mix(a.b(), b.b()),
        mix(a.a(), b.a()),
    )
}

/// Apply an opacity multiplier (`0.0..=1.0`) to an existing design-token color.
pub fn with_alpha(c: Color32, alpha: f32) -> Color32 {
    let a = ((c.a() as f32) * alpha.clamp(0.0, 1.0)).round() as u8;
    Color32::from_rgba_unmultiplied(c.r(), c.g(), c.b(), a)
}

// Clean, airy desktop typography scale
/// Semibold family for headings. Registered in `locale::apply`.
pub fn bold() -> FontFamily {
    FontFamily::Name("bold".into())
}

pub fn font_display() -> FontId {
    FontId::new(23.0, bold())
}

/// Title of a card or a step.
pub fn font_title() -> FontId {
    FontId::new(19.0, bold())
}

pub fn font_section() -> FontId {
    FontId::proportional(14.5)
}

pub fn font_body() -> FontId {
    FontId::proportional(16.0)
}

pub fn font_body_sm() -> FontId {
    FontId::proportional(14.5)
}

pub fn font_button() -> FontId {
    FontId::proportional(14.5)
}

pub fn font_cta() -> FontId {
    FontId::proportional(15.5)
}

pub fn font_mono() -> FontId {
    FontId::monospace(14.0)
}

pub fn font_mono_sm() -> FontId {
    FontId::monospace(13.0)
}

pub fn font_tag() -> FontId {
    FontId::proportional(12.0)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatusTone {
    Pass,
    Warn,
    Fail,
    Neutral,
    Locked,
}

impl StatusTone {
    pub fn fg(self) -> Color32 {
        let p = palette();
        match self {
            StatusTone::Pass => p.verify_pass,
            StatusTone::Warn => p.verify_warn,
            StatusTone::Fail => p.verify_fail,
            StatusTone::Neutral => p.graphite,
            StatusTone::Locked => p.mist_ink,
        }
    }

    pub fn bg(self) -> Color32 {
        let p = palette();
        match self {
            StatusTone::Pass => p.tint_pass,
            StatusTone::Warn => p.tint_warn,
            StatusTone::Fail => p.tint_fail,
            StatusTone::Neutral => p.panel_hover,
            StatusTone::Locked => p.tint_mist,
        }
    }

    pub fn border(self) -> Color32 {
        if self == Self::Neutral {
            palette().hair
        } else {
            self.bg()
        }
    }
}

/// Apply Porcelain Deck Light or Dark studio styling globally.
pub fn apply_theme(ctx: &egui::Context, dark: bool) {
    DARK_MODE.set(dark);
    let p = palette();

    let mut visuals = if dark {
        Visuals::dark()
    } else {
        Visuals::light()
    };

    visuals.dark_mode = dark;
    visuals.override_text_color = Some(p.text);
    visuals.hyperlink_color = p.engrave;
    visuals.faint_bg_color = p.bubble;
    visuals.extreme_bg_color = p.panel;
    visuals.code_bg_color = p.body;
    visuals.warn_fg_color = p.verify_warn;
    visuals.error_fg_color = p.verify_fail;

    visuals.window_fill = p.body;
    visuals.panel_fill = p.body;
    visuals.window_stroke = Stroke::new(1.0_f32, p.hair_strong);
    visuals.window_corner_radius = radius_panel();
    visuals.window_shadow = Shadow {
        offset: [0, 4],
        blur: 14,
        spread: 0,
        color: p.window_shadow,
    };
    visuals.popup_shadow = Shadow {
        offset: [0, 6],
        blur: 18,
        spread: 0,
        color: p.popup_shadow,
    };

    visuals.selection.bg_fill = p.tint_mist;
    visuals.selection.stroke = Stroke::new(1.0_f32, p.engrave);

    // Non-interactive surface
    visuals.widgets.noninteractive.bg_fill = p.panel;
    visuals.widgets.noninteractive.weak_bg_fill = p.panel;
    visuals.widgets.noninteractive.bg_stroke = Stroke::new(1.0_f32, p.hair);
    visuals.widgets.noninteractive.fg_stroke = Stroke::new(1.0_f32, p.text);
    visuals.widgets.noninteractive.corner_radius = CornerRadius::same(10);

    // Inactive control (text inputs, checkboxes, combos)
    visuals.widgets.inactive.bg_fill = p.panel;
    visuals.widgets.inactive.weak_bg_fill = p.panel;
    visuals.widgets.inactive.bg_stroke = Stroke::new(1.0_f32, p.hair_strong);
    visuals.widgets.inactive.fg_stroke = Stroke::new(1.0_f32, p.engrave);
    visuals.widgets.inactive.corner_radius = CornerRadius::same(10);

    // Hovered control
    visuals.widgets.hovered.bg_fill = p.panel_hover;
    visuals.widgets.hovered.weak_bg_fill = p.panel_hover;
    visuals.widgets.hovered.bg_stroke = Stroke::new(1.0_f32, p.engrave);
    visuals.widgets.hovered.fg_stroke = Stroke::new(1.0_f32, p.engrave);
    visuals.widgets.hovered.corner_radius = CornerRadius::same(10);
    visuals.widgets.hovered.expansion = 0.0;

    // Active / pressed control
    visuals.widgets.active.bg_fill = p.panel_hover;
    visuals.widgets.active.weak_bg_fill = p.panel_hover;
    visuals.widgets.active.bg_stroke = Stroke::new(1.2_f32, p.engrave);
    visuals.widgets.active.fg_stroke = Stroke::new(1.0_f32, p.engrave);
    visuals.widgets.active.corner_radius = CornerRadius::same(10);
    visuals.widgets.active.expansion = 0.0;

    // Open dropdown / combo
    visuals.widgets.open.bg_fill = p.panel;
    visuals.widgets.open.weak_bg_fill = p.panel;
    visuals.widgets.open.bg_stroke = Stroke::new(1.0_f32, p.engrave);
    visuals.widgets.open.fg_stroke = Stroke::new(1.0_f32, p.engrave);
    visuals.widgets.open.corner_radius = CornerRadius::same(10);

    visuals.striped = false;
    visuals.button_frame = true;

    ctx.set_visuals(visuals);

    let mut style = (*ctx.style()).clone();
    // Popup contents and disclosures own their springs. Avoid a second egui tween.
    style.animation_time = 0.;
    style
        .text_styles
        .insert(egui::TextStyle::Heading, font_display());
    style.text_styles.insert(egui::TextStyle::Body, font_body());
    style
        .text_styles
        .insert(egui::TextStyle::Monospace, font_mono());
    style
        .text_styles
        .insert(egui::TextStyle::Button, font_button());
    style
        .text_styles
        .insert(egui::TextStyle::Small, font_section());

    style.spacing.item_spacing = egui::vec2(SPACE_SM, SPACE_SM);
    style.spacing.button_padding = egui::vec2(12.0, 6.0);
    style.spacing.interact_size = egui::vec2(36.0, 28.0);
    style.spacing.icon_width = 20.0;
    style.spacing.icon_spacing = 8.0;
    style.spacing.window_margin = egui::Margin::same(SPACE_LG as i8);
    style.spacing.indent = 20.0;
    style.spacing.scroll.bar_width = 8.0;
    style.spacing.scroll.floating = true;
    // Also visible while the mouse is somewhere else. Otherwise nothing tells that a list goes on.
    style.spacing.scroll.dormant_handle_opacity = 0.4;
    ctx.set_style(style);
}

/// Leave the bundled multi-resolution AppIcon.icns in control of the Dock.
/// eframe treats an empty icon as an explicit opt-out, while omitting the
/// viewport icon entirely would install the default egui icon.
#[cfg(target_os = "macos")]
pub fn build_window_icon() -> egui::IconData {
    egui::IconData::default()
}

#[cfg(not(target_os = "macos"))]
pub fn build_window_icon() -> egui::IconData {
    eframe::icon_data::from_png_bytes(include_bytes!("../assets/window.png"))
        .expect("generated window icon")
}
