//! Display strings only. Paths, IDs, CLI arguments and raw logs bypass this catalog.
use eframe::egui::{self, FontData, FontDefinitions, FontFamily};
use std::{cell::Cell, collections::HashMap, fs, path::PathBuf, sync::OnceLock};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum Language {
    #[default]
    English,
    Simplified,
    Traditional,
    Japanese,
}
use Language::*;

const OPTIONS: [(Language, &str, &str); 4] = [
    (English, "en-US", "English (US)"),
    (Simplified, "zh-CN", "简体中文"),
    (Traditional, "zh-TW", "繁體中文"),
    (Japanese, "ja-JP", "日本語"),
];

thread_local! {
    // Windows expands thread_local! to runtime storage even for this const initializer.
    #[cfg_attr(windows, allow(clippy::missing_const_for_thread_local, reason = "already const in source"))]
    static CURRENT: Cell<Language> = const { Cell::new(English) };
}
pub fn current() -> Language {
    CURRENT.get()
}

fn parse(tag: &str) -> Language {
    let tag = tag.trim().replace('_', "-");
    OPTIONS
        .iter()
        .find(|(_, id, _)| id.eq_ignore_ascii_case(&tag))
        .map_or(English, |o| o.0)
}

pub fn tag() -> &'static str {
    OPTIONS[current() as usize].1
}

/// The page that explains the Wi-Fi region numbers.
pub fn wifi_region_help() -> &'static str {
    match current() {
        Simplified | Traditional => {
            "https://github.com/QHXWL/zf-mods/blob/main/docs/features/wifi-region.zh-CN.md"
        }
        English | Japanese => {
            "https://github.com/QHXWL/zf-mods/blob/main/docs/features/wifi-region.md"
        }
    }
}

pub fn init(ctx: &egui::Context, tag: &str) {
    apply(ctx, parse(tag));
}

pub fn apply(ctx: &egui::Context, lang: Language) {
    CURRENT.set(lang);
    let mut defs = FontDefinitions::default();
    // Semibold headings. System fonts add their bold CJK faces to this family.
    defs.families.insert(super::bold(), Vec::new());
    system_fonts(&mut defs, lang);
    bundled_fonts(&mut defs);
    ctx.set_fonts(defs);
    ctx.request_repaint();
}

/// Latin text and figures use the same bundled faces on every system. Only the
/// Chinese and Japanese fallback comes from the system.
fn bundled_fonts(defs: &mut FontDefinitions) {
    for (name, bytes, family) in [
        (
            "Inter",
            &include_bytes!("../../assets/fonts/Inter-Regular.ttf")[..],
            FontFamily::Proportional,
        ),
        (
            "Inter SemiBold",
            &include_bytes!("../../assets/fonts/Inter-SemiBold.ttf")[..],
            super::bold(),
        ),
    ] {
        defs.font_data
            .insert(name.into(), FontData::from_static(bytes).into());
        defs.families
            .entry(family)
            .or_default()
            .insert(0, name.into());
    }
    // Hack ships with egui. Keep it ahead of the system fallbacks.
    if let Some(mono) = defs.families.get_mut(&FontFamily::Monospace) {
        mono.retain(|n| n != "Hack");
        mono.insert(0, "Hack".into());
    }
    // Symbols and any missing CJK glyphs of the bold family.
    let regular = defs.families[&FontFamily::Proportional].clone();
    let heads = defs.families.entry(super::bold()).or_default();
    for name in regular {
        if !heads.contains(&name) {
            heads.push(name);
        }
    }
}

/// Font files are large, and one collection serves several faces and languages. The system maps each
/// file once. It loads only the parts in use, and can take that memory back at any time.
fn font_bytes(path: &str) -> Option<&'static [u8]> {
    static FILES: std::sync::Mutex<Option<HashMap<String, &'static [u8]>>> =
        std::sync::Mutex::new(None);
    let mut files = FILES.lock().unwrap_or_else(|e| e.into_inner());
    let files = files.get_or_insert_with(HashMap::new);
    if let Some(bytes) = files.get(path) {
        return Some(bytes);
    }
    let file = fs::File::open(path).ok()?;
    // SAFETY: these are read-only fonts of the operating system. Nothing writes to them in place.
    let map: &'static memmap2::Mmap = Box::leak(Box::new(unsafe { memmap2::Mmap::map(&file) }.ok()?));
    let bytes: &'static [u8] = map;
    files.insert(path.to_owned(), bytes);
    Some(bytes)
}

// egui centers fallback faces using their full line gap. Hiragino adds
// half an em of leading, so align its baseline with the primary UI face.
type Face<'a> = (&'a str, u32, f32);

fn prepend(
    defs: &mut FontDefinitions,
    families: &[FontFamily],
    (path, index, offset): Face<'_>,
) -> bool {
    let Some(bytes) = font_bytes(path) else {
        return false;
    };
    if index > 0
        && (bytes.get(..4) != Some(b"ttcf")
            || bytes
                .get(8..12)
                .is_none_or(|n| u32::from_be_bytes(n.try_into().unwrap()) <= index))
    {
        return false;
    }
    let mut data = FontData::from_static(bytes);
    data.index = index;
    data.tweak.y_offset_factor = offset;
    let name = format!("{path}#{index}");
    defs.font_data.insert(name.clone(), data.into());
    for family in families {
        defs.families
            .entry(family.clone())
            .or_default()
            .insert(0, name.clone());
    }
    true
}

#[cfg(target_os = "macos")]
fn system_fonts(defs: &mut FontDefinitions, lang: Language) {
    use FontFamily::{Monospace, Proportional};
    let both = &[Proportional, Monospace];
    // UI faces selected by Core Text for ja, zh-Hans and zh-Hant.
    let japanese = ("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc", 1, 0.28);
    let add_chinese = |defs: &mut FontDefinitions| {
        // The reserved PingFangUI face uses Apple's hvgl outlines, which
        // egui can't rasterize. Use the installed desktop PingFang collection.
        if let Some(path) = pingfang() {
            if let Some(file) = path.to_str() {
                let index = if lang == Traditional { 2 } else { 3 };
                if prepend(defs, both, (file, index, 0.)) {
                    prepend(defs, &[super::bold()], (file, index + 8, 0.));
                    return;
                }
            }
        }
        prepend(
            defs,
            both,
            (
                "/System/Library/Fonts/STHeiti Light.ttc",
                u32::from(lang != Traditional),
                0.,
            ),
        );
    };
    if lang == Japanese {
        add_chinese(defs);
    }
    prepend(defs, both, japanese);
    prepend(
        defs,
        &[super::bold()],
        ("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", 1, 0.28),
    );
    if lang != Japanese {
        add_chinese(defs);
    }
}

#[cfg(target_os = "macos")]
fn pingfang() -> Option<PathBuf> {
    let system = PathBuf::from("/System/Library/Fonts/PingFang.ttc");
    if system.is_file() {
        return Some(system);
    }
    // Newer macOS releases keep downloaded fonts in versioned asset folders.
    fs::read_dir("/System/Library/AssetsV2")
        .ok()?
        .flatten()
        .filter(|dir| {
            dir.file_name()
                .to_string_lossy()
                .starts_with("com_apple_MobileAsset_Font")
        })
        .flat_map(|dir| fs::read_dir(dir.path()).into_iter().flatten().flatten())
        .map(|entry| entry.path().join("AssetData/PingFang.ttc"))
        .find(|path| path.is_file())
}

#[cfg(target_os = "windows")]
fn system_fonts(defs: &mut FontDefinitions, lang: Language) {
    use FontFamily::{Monospace, Proportional};
    let dir = std::env::var_os("WINDIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("C:/Windows"))
        .join("Fonts");
    let mut add = |name: &str, families: &[FontFamily]| {
        if let Some(path) = dir.join(name).to_str() {
            // Yu Gothic has the same half em of leading as Hiragino.
            let offset = if name.starts_with("YuGoth") { 0.28 } else { 0. };
            prepend(defs, families, (path, 0, offset));
        }
    };
    add("seguisym.ttf", &[Proportional, Monospace]);
    for fallback in [
        "meiryo.ttc",
        "yugothm.ttc",
        "msgothic.ttc",
        "mingliub.ttc",
        "simsun.ttc",
    ] {
        add(fallback, &[Proportional, Monospace]);
    }
    let preferred = match lang {
        Japanese => "YuGothR.ttc",
        Traditional => "msjh.ttc",
        _ => "msyh.ttc",
    };
    for name in ["msjh.ttc", "msyh.ttc", "YuGothR.ttc"]
        .into_iter()
        .filter(|n| *n != preferred)
        .chain([preferred])
    {
        add(name, &[Proportional, Monospace]);
    }
    for name in ["msjhbd.ttc", "msyhbd.ttc", "YuGothB.ttc"] {
        add(name, &[super::bold()]);
    }
    add(
        match lang {
            Japanese => "YuGothB.ttc",
            Traditional => "msjhbd.ttc",
            _ => "msyhbd.ttc",
        },
        &[super::bold()],
    );
}

#[cfg(not(any(target_os = "macos", target_os = "windows")))]
fn system_fonts(defs: &mut FontDefinitions, lang: Language) {
    use FontFamily::{Monospace, Proportional};
    let index = match lang {
        Japanese => 0,
        Traditional => 3,
        _ => 2,
    };
    for path in [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    ] {
        if prepend(defs, &[Proportional, Monospace], (path, index, 0.)) {
            break;
        }
    }
    for (name, family) in [("sans-serif", Proportional), ("monospace", Monospace)] {
        if let Ok(output) = std::process::Command::new("fc-match")
            .args(["-f", "%{file}", name])
            .output()
        {
            prepend(
                defs,
                &[family],
                (String::from_utf8_lossy(&output.stdout).trim(), 0, 0.),
            );
        }
    }
}

pub fn selector(ui: &mut egui::Ui) -> bool {
    let lang = current();
    let mut next = lang;
    let picker = egui::ComboBox::from_id_salt("studio_language")
        .width(136.)
        .selected_text(OPTIONS[lang as usize].2)
        .show_ui(ui, |ui| {
            crate::widgets::popup(ui);
            for (id, _, name) in OPTIONS {
                let row = ui.selectable_value(&mut next, id, name);
                crate::widgets::feedback(ui, &row);
                if row.clicked() {
                    // Also for a choice by keyboard or VoiceOver, which is no mouse click.
                    ui.memory_mut(|m| m.close_popup());
                }
            }
        })
        .response
        .on_hover_text(t("Language"));
    crate::widgets::feedback(ui, &picker);
    if lang != next {
        apply(ui.ctx(), next);
    }
    lang != next
}

type Catalog = HashMap<&'static str, [&'static str; 3]>;
fn catalog() -> &'static Catalog {
    static STRINGS: OnceLock<Catalog> = OnceLock::new();
    STRINGS.get_or_init(|| {
        include_str!("translations.tsv")
            .lines()
            .skip(1)
            .map(|line| {
                let mut fields = line.split('\t');
                let en = fields.next().unwrap_or_default();
                (en, std::array::from_fn(|_| fields.next().unwrap_or(en)))
            })
            .collect()
    })
}

pub fn t(english: &str) -> &str {
    match current() {
        English => english,
        lang => catalog()
            .get(english)
            .map_or(english, |row| row[lang as usize - 1]),
    }
}

/// The text belongs to the app and is not a technical message from a tool.
pub fn known(english: &str) -> bool {
    catalog().contains_key(english)
}

// Format translated templates in one pass. A filename containing braces
// must never be interpreted as a second placeholder.
pub fn fill(template: &str, values: &[&dyn std::fmt::Display]) -> String {
    use std::fmt::Write;
    let mut parts = t(template).split("{}");
    let mut out = parts.next().unwrap_or_default().to_owned();
    for (value, part) in values.iter().zip(parts) {
        let _ = write!(out, "{value}{part}");
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn supported_tags_and_fallback() {
        for (lang, code, _) in OPTIONS {
            assert_eq!(parse(&code.to_lowercase()), lang);
        }
        assert_eq!(parse("zh_TW"), Traditional);
        assert_eq!(parse("fr-FR"), English);
    }
    #[test]
    fn complete_catalog() {
        let rows = include_str!("translations.tsv").lines().skip(1);
        assert_eq!(
            catalog().len(),
            rows.clone().count(),
            "duplicate translation"
        );
        for row in rows {
            let columns: Vec<_> = row.split('\t').collect();
            assert_eq!(columns.len(), 4, "{row}");
            for col in &columns {
                assert!(!col.trim().is_empty(), "{row}");
                assert_eq!(
                    col.matches("{}").count(),
                    columns[0].matches("{}").count(),
                    "{row}"
                );
            }
        }
    }
    #[test]
    fn library_display_strings_are_translated() {
        use zf_repacker_core::modlib::{embedded_library_info, AF_BANK_ID};
        let lib = embedded_library_info().unwrap();
        let check = |s: &str| assert!(s.is_empty() || catalog().contains_key(s), "missing {s}");
        for bank in lib.banks.iter().filter(|b| b.id != AF_BANK_ID) {
            check(&bank.name);
            check(&bank.tagline);
            for feature in &bank.features {
                check(&feature.title);
            }
        }
        for slot in lib.af_slots {
            check(&slot.name);
            for v in slot.variants {
                if !v.is_stock {
                    check(&v.label);
                }
                check(&v.best_for);
                check(&v.strengths);
                check(&v.tradeoffs);
            }
        }
    }

    // Some system fonts have a character map but no outlines egui can
    // rasterize. Check the actual glyph rectangles as well as coverage.
    #[cfg(any(windows, target_os = "macos"))]
    #[test]
    fn system_fonts_draw_localized_labels() {
        for (language, _, label) in OPTIONS {
            let ctx = egui::Context::default();
            apply(&ctx, language);
            let _ = ctx.run(Default::default(), |ctx| {
                ctx.fonts(|fonts| {
                    let mut chars = std::collections::BTreeSet::new();
                    for row in include_str!("translations.tsv").lines().skip(1) {
                        chars.extend(row.split('\t').nth(language as usize).unwrap().chars());
                    }
                    chars.extend(label.chars());
                    chars.extend("▶▼".chars());
                    let sample = chars
                        .into_iter()
                        .filter(|c| !c.is_whitespace())
                        .collect::<String>();
                    let font = crate::theme::font_body_sm();
                    let text = fonts.layout_no_wrap(sample, font.clone(), egui::Color32::WHITE);
                    for glyph in text.rows.iter().flat_map(|row| &row.glyphs) {
                        assert!(
                            fonts.has_glyph(&font, glyph.chr) && glyph.uv_rect.size.x > 0.,
                            "{language:?} missing {:?}",
                            glyph.chr
                        );
                    }
                })
            });
        }
        CURRENT.set(English);
    }

    /// Meiryo is an optional feature of Windows 10 and 11. The other files are on every edition, but
    /// the app must stay readable without any single one of them.
    #[cfg(windows)]
    #[test]
    fn text_is_readable_when_a_font_file_is_missing() {
        let files = [
            "meiryo.ttc", "yugothm.ttc", "msgothic.ttc", "mingliub.ttc", "simsun.ttc", "msjh.ttc", "msyh.ttc",
            "YuGothR.ttc", "msjhbd.ttc", "msyhbd.ttc", "YuGothB.ttc",
        ];
        for missing in files.map(|file| ["meiryo.ttc", file]) {
            for (language, ..) in OPTIONS {
                let ctx = egui::Context::default();
                let mut defs = FontDefinitions::default();
                defs.families.insert(super::super::bold(), Vec::new());
                system_fonts(&mut defs, language);
                let gone = |name: &str| missing.iter().any(|file| name.ends_with(&format!("{file}#0")));
                defs.font_data.retain(|name, _| !gone(name));
                defs.families.values_mut().for_each(|names| names.retain(|name| !gone(name)));
                bundled_fonts(&mut defs);
                ctx.set_fonts(defs);
                let _ = ctx.run(Default::default(), |ctx| {
                    ctx.fonts(|fonts| {
                        for family in [FontFamily::Proportional, FontFamily::Monospace, super::super::bold()] {
                            let font = egui::FontId::new(13., family);
                            for row in include_str!("translations.tsv").lines().skip(1) {
                                let text = row.split('\t').nth(language as usize).unwrap();
                                assert!(fonts.has_glyphs(&font, text), "{language:?} without {missing:?}: {text}");
                            }
                        }
                    });
                });
            }
        }
    }

    #[test]
    fn interpolation_is_literal() {
        assert_eq!(fill("{} and {}", &[&"a{}b", &"c"]), "a{}b and c");
    }

    /// Text of two fonts in one line must not jump up and down.
    #[cfg(windows)]
    #[test]
    fn east_asian_text_sits_on_the_latin_line() {
        for lang in [Japanese, Simplified, Traditional] {
            let ctx = egui::Context::default();
            super::super::apply_theme(&ctx, false);
            apply(&ctx, lang);
            let _ = ctx.run(egui::RawInput::default(), |_| {});
            for family in [FontFamily::Proportional, super::super::bold()] {
                let font = egui::FontId::new(40., family.clone());
                let line = ctx.fonts(|f| f.layout_no_wrap("H国".into(), font, egui::Color32::BLACK));
                let middle: Vec<f32> = line.rows[0]
                    .glyphs
                    .iter()
                    .map(|g| g.pos.y + g.uv_rect.offset.y + g.uv_rect.size.y / 2.)
                    .collect();
                assert!((middle[0] - middle[1]).abs() < 4., "{lang:?} {family:?} {middle:?}");
            }
        }
    }
}
