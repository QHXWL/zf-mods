use super::*;
use eframe::App;
use egui::{Context, RawInput, Rect, Shape, ViewportId};
use zf_repacker_core::sd::DriveKind;

// Render the actual shell without restoring user files, scanning devices or starting jobs.
/// Windows in points that are smaller than the pages.
const SMALL_WINDOWS: [(f32, f32); 7] =
    [(640., 450.), (800., 600.), (853., 480.), (910., 485.), (960., 600.), (1024., 600.), (1203., 618.)];

/// The page that `fit_pages` makes for such a window.
fn page_of((w, h): (f32, f32)) -> (f32, f32) {
    let zoom = (w / 1024.).min(h / 720.);
    (w / zoom, h / zoom)
}

#[test]
fn responsive_layout() {
    for language in ["en-US", "zh-CN", "zh-TW", "ja-JP"] {
        let ctx = Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut frame = eframe::Frame::_new_kittest();
        let prefs = UserPrefs {
            language: language.into(),
            reduce_motion: true,
            wifi_region_on: true,
            sapp_backup_dir: "/Studio/Backup".into(),
            ..Default::default()
        };
        let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
        app.sapp_bundle_error = None;
        app.sapp_stock_eg_path = format!("~/{}stock-eg.bin", "撮影用 Studio long folder/".repeat(12));
        app.mod_stage_sd_target = "/Volumes/TEST".into();
        app.detected_volumes.push(DetectedVolume {
            name: "撮影用カード Studio Card ".repeat(8),
            drive_name: "Reader".into(),
            capacity_bytes: 64_000_000_000,
            capacity_display: "64 GB".into(),
            drive_type: DriveKind::SdCard,
            protocol: "USB".into(),
            path: app.mod_stage_sd_target.clone().into(),
            is_nikon_hint: false,
            mount_id: None,
        });
        for (tab, custom) in [
            (ActiveTab::ModStudio, false),
            (ActiveTab::AfModels, false),
            (ActiveTab::SappFlash, false),
            (ActiveTab::BuildEg, false),
            (ActiveTab::BuildEg, true),
        ] {
            app.set_tab(tab);
            app.build_fw_custom_eg = custom;
            if custom {
                app.detected_volumes[0].drive_type = DriveKind::ExternalSsd;
            }
            let small = SMALL_WINDOWS.map(page_of).map(|(w, h)| (w, h, 1.));
            for (w, h, scale) in small.into_iter().chain([
                (1024., 720., 1.),
                (1083., 900., 1.),
                (1084., 1080., 1.),
                (1133., 720., 1.),
                (1134., 720., 1.),
                (1181., 900., 1.),
                (1280., 900., 1.25),
                (1440., 960., 1.5),
                (1920., 1080., 2.),
            ]) {
                let screen = Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(w, h));
                let mut input = RawInput {
                    screen_rect: Some(screen),
                    ..Default::default()
                };
                input
                    .viewports
                    .get_mut(&ViewportId::ROOT)
                    .unwrap()
                    .native_pixels_per_point = Some(scale);
                app.sapp_last_port_scan = std::time::Instant::now();
                let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
                let case = format!("{language} {tab:?} {w}×{h} @{scale}");
                let picker = check_frame(output, screen, &case, true);
                if tab == ActiveTab::BuildEg {
                    let field = picker.unwrap_or_else(|| panic!("Missing dock picker at {case}"));
                    if !custom && w == 1024. {
                        // The clickable row used to wrap out of view below the drive badge.
                        let pos = field.center();
                        let mut menu = None;
                        for pressed in [Some(true), Some(false), None, None] {
                            let mut events = vec![egui::Event::PointerMoved(pos)];
                            if let Some(pressed) = pressed {
                                events.push(egui::Event::PointerButton {
                                    pos,
                                    button: egui::PointerButton::Primary,
                                    pressed,
                                    modifiers: egui::Modifiers::NONE,
                                });
                            }
                            let input = RawInput {
                                screen_rect: Some(screen),
                                events,
                                ..Default::default()
                            };
                            menu = Some(ctx.run(input, |ctx| app.update(ctx, &mut frame)));
                        }
                        assert!(
                            menu.unwrap().shapes.iter().any(|item| {
                                let Shape::Text(t) = &item.shape else {
                                    return false;
                                };
                                !field.contains(t.pos)
                                    && t.galley.text().contains("撮影用カード")
                                    && item.clip_rect.contains(t.pos)
                            }),
                            "Drive name missing from popup at {case}"
                        );
                        ctx.memory_mut(|m| m.close_popup());
                    }
                }
            }
        }
    }
}

// The longest realistic fresh-card dialog must fit the smallest window in every language.
#[test]
fn fresh_card_dialog_fits_and_blocks_unsuitable_cards() {
    use zf_repacker_core::sd::CardProblem;
    for language in ["en-US", "zh-CN", "zh-TW", "ja-JP"] {
        let ctx = Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut frame = eframe::Frame::_new_kittest();
        let prefs = UserPrefs {
            language: language.into(),
            reduce_motion: true,
            sapp_backup_dir: "/Studio/Backup".into(),
            ..Default::default()
        };
        let root = tempfile::tempdir().unwrap();
        let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
        app.sapp_bundle_error = None;
        app.set_tab(ActiveTab::SappFlash);
        app.mod_stage_sd_target = root.path().display().to_string();
        app.detected_volumes.push(DetectedVolume {
            name: "NIKON Z F".into(),
            drive_name: "Reader".into(),
            capacity_bytes: 64_000_000_000,
            capacity_display: "64 GB".into(),
            drive_type: DriveKind::SdCard,
            protocol: "USB".into(),
            path: root.path().into(),
            is_nikon_hint: true,
            mount_id: None,
        });
        for problems in [
            vec![],
            vec![CardProblem::Gpt, CardProblem::OtherSapp("SAPPLED-OLD.BIN".into())],
        ] {
            let blocked = !problems.is_empty();
            app.open_review(Review::Stage(root.path().into()));
            app.sapp_card = Some((
                root.path().into(),
                BootCard {
                    problems,
                    layout_unknown: false,
                    has_photos: true,
                },
            ));
            app.sapp_confirmed = true;
            let screen = Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1024., 720.));
            let mut output = None;
            for _ in 0..3 {
                app.sapp_last_port_scan = std::time::Instant::now();
                let input = RawInput {
                    screen_rect: Some(screen),
                    ..Default::default()
                };
                output = Some(ctx.run(input, |ctx| app.update(ctx, &mut frame)));
            }
            let output = output.unwrap();
            let expected = [
                t("Copy SAPP to this card?"),
                t("Continue"),
                t(if blocked {
                    "This card has a GPT partition table. The camera cannot start SAPP from it. Format the card in this app, or on the computer as exFAT with Master Boot Record."
                } else {
                    "The card format is suitable for SAPP."
                }),
            ];
            for label in expected {
                assert!(
                    output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text)
                        if text.galley.text() == label
                            && screen.contains_rect(text.visual_bounding_rect()))),
                    "{language} missing or cut off: {label}"
                );
            }
        }
    }
}

// Every guided USB screen, in every language, at the smallest and a usual window size.
#[test]
fn guided_usb_screens_fit() {
    for language in ["en-US", "zh-CN", "zh-TW", "ja-JP"] {
        for state in [
            "card", "ready", "connect", "connected", "working", "backup", "verify", "backed-up", "sha", "write", "checked", "finished",
            "failed", "boot", "original", "lost", "unknown", "recovery", "snor", "snor-unclear", "snor-last", "works", "snor-works", "recovery-start", "snor-start", "caution", "drive", "folder", "reading", "writing", "close", "close-last", "unfinished", "unfinished-settings", "caution-settings", "failed-settings", "finished-settings", "same", "same-settings", "unfinished-older", "erased", "connect-open", "connect-settings", "connect-older", "unchecked-open", "differs-open", "differs-settings", "outside-open", "outside-settings", "finished-outside", "same-outside", "failed-older", "recovery-older", "connect-boot", "backup-boot", "recovery-boot", "snor-boot", "finished-boot", "unfinished-boot", "format", "format-last", "gpt", "gpt-format", "gpt-last", "copy", "copy-last", "review", "last",
            "agree",
        ] {
            let ctx = Context::default();
            let cc = eframe::CreationContext::_new_kittest(ctx.clone());
            let mut frame = eframe::Frame::_new_kittest();
            let prefs = UserPrefs {
                language: language.into(),
                reduce_motion: true,
                ..Default::default()
            };
            let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
            app.set_tab(ActiveTab::SappFlash);
            app.preview_usb(state);
            for (w, h) in SMALL_WINDOWS.map(page_of).into_iter().chain([(1024., 720.), (1280., 900.)]) {
                let screen = Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(w, h));
                let mut output = None;
                for _ in 0..3 {
                    app.sapp_last_port_scan = std::time::Instant::now();
                    let input = RawInput {
                        screen_rect: Some(screen),
                        ..Default::default()
                    };
                    output = Some(ctx.run(input, |ctx| app.update(ctx, &mut frame)));
                }
                let output = output.unwrap();
                let case = format!("{language} {state} {w}×{h}");
                // The main action of each screen must be visible without scrolling.
                let action = match state {
                    "unfinished-boot" => "Close",
                    _ if app.boot_alarm => crate::views::sapp_flash::BOOT_CHANGED,
                    "connect-open" | "connect-settings" | "connect-older" => "2 or 3 blinks: the camera is still in SAPP. Leave it on and only check the connection below.",
                    "unchecked-open" => "Check again",
                    "differs-open" => "Check again",
                    "differs-settings" | "outside-open" | "outside-settings" => "Start recovery",
                    "failed-older" => "Start recovery",
                    "recovery-older" => "Check without writing",
                    "card" => "Format card…",
                    "recovery-start" | "snor-start" => "I have a SAPP card",
                    "ready" => "Copy SAPPLED.BIN…",
                    "reading" | "writing" => "Transfer log",
                    "close" => "Close anyway…",
                    "close-last" => "Close the app now",
                    "unfinished" | "unfinished-settings" | "unfinished-older" => "Open Recovery",
                    "drive" => "Yes, use this drive",
                    "folder" => "Choose a folder…",
                    "original" => "Choose the original C 3.01…",
                    "lost" => "Do not touch it",
                    "caution" | "caution-settings" => "Normal recovery (EG)",
                    "works" | "snor-works" => "Yes, it works",
                    "snor-last" => "Restore to camera now",
                    "connect" => "Refresh USB SAPP Ports",
                    "connected" => "Check connection",
                    "working" => "THE CAMERA IS FULLY WORKING",
                    "backup" => "Back up now",
                    "verify" => "Compare with the camera",
                    "sha" => "Choose a file…",
                    "backed-up" => "Next · Build / Flash",
                    "write" | "recovery" | "erased" | "snor" => "Check without writing",
                    "snor-unclear" => "Use this file",
                    "checked" | "unknown" => "Write to camera…",
                    "finished" | "finished-outside" => "Start over",
                    "failed" | "failed-settings" | "finished-settings" | "same-settings" => "Start recovery",
                    "format" | "gpt" | "gpt-format" | "copy" | "review" => "Continue",
                    "format-last" if cfg!(windows) => "Open the Windows format window",
                    "gpt-last" if cfg!(windows) => "Open Disk Management",
                    "format-last" | "gpt-last" => "Delete and format",
                    "copy-last" => "Copy SAPPLED.BIN",
                    "last" => "Write to camera now",
                    "same" | "same-outside" => "Unplug USB-C, take the battery out and put it back in. Turn the lever to photo and switch the camera on without any buttons. If it does not work with this firmware, choose another backup in Recovery.",
                    _ => "I understand and agree",
                };
                assert!(
                    output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text)
                        if text.galley.text() == t(action)
                            && screen.contains_rect(text.visual_bounding_rect()))),
                    "{case} does not show {action}"
                );
                // Flash is only in the top bar after a compared backup, and recovery has no mods.
                let bar: Vec<_> = app.top_steps().iter().map(|s| s.label).collect();
                let recovery = matches!(state, "recovery" | "recovery-older" | "recovery-boot" | "snor-boot" | "erased" | "same" | "same-settings" | "same-outside" | "snor" | "snor-unclear" | "snor-last" | "works" | "snor-works" | "recovery-start" | "snor-start");
                assert_eq!(
                    bar.contains(&"Build / Flash"),
                    matches!(state, "backed-up" | "sha" | "original" | "lost" | "unknown" | "write" | "checked" | "finished" | "finished-settings" | "finished-outside" | "failed" | "failed-settings" | "failed-older" | "unchecked-open" | "differs-open" | "differs-settings" | "outside-open" | "outside-settings" | "finished-boot" | "boot" | "review" | "last" | "writing" | "close" | "close-last"),
                    "{case} {bar:?}"
                );
                assert_eq!(bar == ["Prepare", "Recovery"], recovery, "{case}");
                // The SD card build belongs to step 3 only.
                assert_eq!(
                    output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text)
                        if text.galley.text() == t("SD Card FW Build"))),
                    !recovery && !app.boot_alarm && matches!(app.usb_step, UsbStep::Card | UsbStep::Connect),
                    "{case} SD card"
                );
                // Reading and writing show the newest log line and a filled progress bar.
                if matches!(state, "reading" | "writing") {
                    let newest = if state == "reading" { "chunk 4/8" } else { "[120/339]" };
                    assert!(
                        output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text)
                            if text.galley.text().contains(newest)
                                && s.clip_rect.contains_rect(text.visual_bounding_rect()))),
                        "{case} log"
                    );
                    let bars = [8., 10., 12., 14.].map(|h| meter_fractions(&output, h));
                    assert!(bars.iter().flatten().any(|&f| f > 0.3 && f < 0.7), "{case} {bars:?}");
                }
                // A changed bootloader is the one failure without a way on: no restart, no recovery.
                if app.boot_alarm {
                    for label in ["Start recovery", "Check again", "Start over", "Write to camera…", "Open Recovery", "The camera already works", "1. Unplug USB-C.", "What the green lamp means"] {
                        assert!(!output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text)
                            if text.galley.text() == t(label))), "{case} offers {label}");
                    }
                }
                // A check is offered again only after a complete write of the firmware alone.
                let again = output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text) if text.galley.text() == t("Check again")));
                assert!(!again || matches!(state, "unchecked-open" | "differs-open" | "checked" | "unknown" | "same" | "same-settings" | "same-outside" | "review" | "last" | "snor-last" | "works" | "snor-works"), "{case} Check again");
                // A found difference has its own page, which never speaks of a restart.
                let says = |label: &str| output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text) if text.galley.text() == t(label)));
                assert_eq!(says("The camera differs from the new firmware."), state == "differs-open", "{case}");
                assert_eq!(says("The settings may be wrong."), matches!(state, "differs-settings" | "outside-settings"), "{case}");
                assert_eq!(says("The firmware is complete. Another area may still differ."), state == "finished-outside", "{case}");
                assert_eq!(says("An earlier check found a difference in an area outside the firmware. This area was not repaired and may still differ."), matches!(state, "finished-outside" | "same-outside"), "{case}");
                assert_eq!(says("Everything was written. Only the final check is missing."), state == "unchecked-open", "{case}");
                assert_eq!(says("An area outside the firmware differs."), state.starts_with("outside"), "{case}");
                assert!(!(state.starts_with("differs") || state.starts_with("outside")) || !says(crate::views::sapp_flash::FAULT), "{case} restart");
                // ZFlashKit is the way on when this app fails, but it writes no settings.
                assert_eq!(
                    output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text) if text.galley.text() == t("AnyZcam/ZFlashKit  ↗"))),
                    matches!(state, "failed" | "differs-open" | "outside-open" | "recovery" | "erased" | "same" | "same-outside" | "works"),
                    "{case} ZFlashKit"
                );
                // Recovery is marked on every page, together with the way back.
                let shows = |label: &str| {
                    output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text)
                        if text.galley.text() == t(label)
                            && screen.contains_rect(text.visual_bounding_rect())))
                };
                assert_eq!(shows("← Back to normal mode"), recovery, "{case}");
                // Open settings are named without scrolling, wherever recovery starts or seems done.
                let left = ["The settings may be half-written too, so choose both files again: the firmware and the settings.",
                    "The firmware is complete, but the settings of the camera whose write stopped may still be half-written. To restore both, connect that camera, not another one, and choose Start recovery."];
                assert_eq!(left.iter().any(|text| shows(text)), state.ends_with("-settings") && state != "connect-settings", "{case} settings");
                assert_eq!(shows("If you used the advanced recovery, choose both files again: the firmware and the settings."), matches!(state, "unfinished-older" | "failed-older"), "{case} older");
                if state == "finished-settings" {
                    assert!(shows("The firmware is complete. The settings are not confirmed."), "{case} title");
                }
                // The first page of a recovery says what it needs.
                assert_eq!(shows("Before you start"), state.ends_with("-start"), "{case}");
                assert_eq!(
                    shows("RECOVERY MODE · firmware only (EG)")
                        || shows("RECOVERY MODE · settings and firmware (SNOR + EG)"),
                    recovery,
                    "{case}"
                );
                // Why a settings file is asked about is never cut off.
                if state == "snor-unclear" {
                    for label in [crate::sapp_guard::UNCLEAR_SETTINGS, "I want to use this file anyway."] {
                        assert!(
                            output.shapes.iter().any(|s| matches!(&s.shape, Shape::Text(text)
                                if text.galley.text() == t(label) && !text.galley.elided
                                    && screen.contains_rect(text.visual_bounding_rect()))),
                            "{case} cuts {label}"
                        );
                    }
                }
                if !app.dialog_open() {
                    let reads = matches!(state, "working" | "backup" | "backup-boot" | "verify" | "backed-up" | "reading");
                    check_frame(output, screen, &case, !reads);
                }
            }
        }
    }
}

type RunFrame<'a> = dyn FnMut(&mut RepackerApp, Vec<egui::Event>, bool) -> (egui::FullOutput, Vec<egui::ViewportCommand>)
    + 'a;

// Nothing else can be used during a transfer, and closing the window asks twice.
#[test]
fn transfer_locks_the_app_and_closing_asks_twice() {
    let ctx = Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut frame = eframe::Frame::_new_kittest();
    let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
    app.set_tab(ActiveTab::SappFlash);
    app.preview_usb("writing");
    let screen = Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.));
    let mut run = |app: &mut RepackerApp, events: Vec<egui::Event>, close: bool| {
        let mut input = RawInput {
            screen_rect: Some(screen),
            events,
            ..Default::default()
        };
        if close {
            let root = input.viewports.get_mut(&ViewportId::ROOT).unwrap();
            root.events.push(egui::ViewportEvent::Close);
        }
        app.sapp_last_port_scan = std::time::Instant::now();
        let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
        let commands = output.viewport_output[&ViewportId::ROOT].commands.clone();
        (output, commands)
    };
    let find = |output: &egui::FullOutput, label: &str| {
        output.shapes.iter().find_map(|s| match &s.shape {
            Shape::Text(text) if text.galley.text() == t(label) => {
                Some(text.visual_bounding_rect().center())
            }
            _ => None,
        })
    };
    let click = |pos: egui::Pos2, pressed| {
        vec![
            egui::Event::PointerMoved(pos),
            egui::Event::PointerButton {
                pos,
                button: egui::PointerButton::Primary,
                pressed,
                modifiers: egui::Modifiers::NONE,
            },
        ]
    };
    for _ in 0..3 {
        run(&mut app, vec![], false);
    }
    let (output, _) = run(&mut app, vec![], false);
    // Buttons of the top bar and the right side do nothing, and neither do shortcuts.
    for label in ["Select Mods", "AF Models", "Back to AF Models", "Dark"] {
        let pos = find(&output, label).unwrap_or_else(|| panic!("{label}"));
        run(&mut app, click(pos, true), false);
        run(&mut app, click(pos, false), false);
    }
    let key = |key, modifiers| egui::Event::Key {
        key,
        physical_key: None,
        pressed: true,
        repeat: false,
        modifiers,
    };
    run(&mut app, vec![key(egui::Key::Num1, egui::Modifiers::COMMAND)], false);
    assert!(app.tab == ActiveTab::SappFlash && !app.dark_mode);
    // The window stays open. One yes is not enough.
    let canceled = |c: &[egui::ViewportCommand]| c.contains(&egui::ViewportCommand::CancelClose);
    let closed = |c: &[egui::ViewportCommand]| c.contains(&egui::ViewportCommand::Close);
    let (_, commands) = run(&mut app, vec![], true);
    assert!(canceled(&commands) && app.close_ask == Some(false));
    let press = |app: &mut RepackerApp,
                     run: &mut RunFrame<'_>,
                     label: &str| {
        run(app, vec![], false);
        let (output, _) = run(app, vec![], false);
        let pos = find(&output, label).unwrap_or_else(|| panic!("{label}"));
        let mut commands = run(app, click(pos, true), false).1;
        commands.extend(run(app, click(pos, false), false).1);
        commands
    };
    assert!(!closed(&press(&mut app, &mut run, "Close anyway…")));
    assert_eq!(app.close_ask, Some(true));
    assert!(!closed(&press(&mut app, &mut run, "Close the app now")), "needs the checkbox");
    press(&mut app, &mut run, "Keep the app open");
    assert!(app.close_ask.is_none() && app.is_sapp_running());
    run(&mut app, vec![], true);
    press(&mut app, &mut run, "Close anyway…");
    app.close_sure = true;
    assert!(closed(&press(&mut app, &mut run, "Close the app now")));
    let (_, commands) = run(&mut app, vec![], true);
    assert!(!canceled(&commands), "after two confirmations the app closes");
}

// A page that is measured again in every frame would flicker and waste power.
#[test]
fn layout_settles_after_the_first_frames() {
    for state in ["ready", "backup", "reading", "writing", "recovery", "snor", "checked"] {
        for (w, h) in [(1024., 720.), (1280., 900.)] {
            let ctx = Context::default();
            let cc = eframe::CreationContext::_new_kittest(ctx.clone());
            let mut frame = eframe::Frame::_new_kittest();
            let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
            app.set_tab(ActiveTab::SappFlash);
            app.preview_usb(state);
            let mut passes = Vec::new();
            for _ in 0..12 {
                app.sapp_last_port_scan = std::time::Instant::now();
                let before = ctx.cumulative_pass_nr();
                let input = RawInput {
                    screen_rect: Some(Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(w, h))),
                    ..Default::default()
                };
                let _ = ctx.run(input, |ctx| app.update(ctx, &mut frame));
                passes.push(ctx.cumulative_pass_nr() - before);
            }
            assert!(passes[6..].iter().all(|&n| n == 1), "{state} {w}: {passes:?}");
        }
    }
}

fn check_frame(output: egui::FullOutput, screen: Rect, case: &str, warns: bool) -> Option<Rect> {
    let (w, h) = (screen.width(), screen.height());
    let mut text: Vec<Rect> = vec![];
    let mut picker = None;
    let mut has_disclaimer_bg = false;
    let mut disclaimer_text = String::new();
    for item in output.shapes {
        let clip = item.clip_rect.intersect(screen);
        let mut stack = vec![item.shape];
        while let Some(shape) = stack.pop() {
            let check = |r: Rect| {
                assert!(
                    r.left() >= clip.left() - 0.55 && r.right() <= clip.right() + 0.55,
                    "{case} clipped {r:?} in {clip:?}"
                )
            };
            match shape {
                Shape::Vec(v) => stack.extend(v),
                Shape::Rect(shape) if shape.rect.intersects(clip) => {
                    let r = shape.rect;
                    if shape.fill == theme::DISCLAIMER_BANNER
                        && r.bottom() <= h - theme::BASEPLATE_HEIGHT + 1.
                        && r.width() >= w - 4.
                    {
                        has_disclaimer_bg = true;
                    }
                    if shape.stroke.width > 0. {
                        check(r);
                        if r.top() >= h - 150. && r.width() == 300. && r.height() == 32. {
                            assert!(
                                r.right() <= w - theme::INSPECTOR_RAIL_WIDTH - 25.
                                    && r.bottom() <= h - theme::BASEPLATE_HEIGHT
                            );
                            picker = Some(r);
                        }
                    }
                }
                Shape::Text(shape) => {
                    for row in &shape.galley.rows {
                        let r = row.rect.translate(shape.pos.to_vec2());
                        if !clip.intersects(r) || row.text().trim().is_empty() {
                            continue;
                        }
                        if shape.galley.job.sections.iter().any(|s| s.format.color == theme::DISCLAIMER_TEXT)
                            && r.bottom() <= h - theme::BASEPLATE_HEIGHT + 1.
                            && r.top() >= h - theme::BASEPLATE_HEIGHT - 90.
                        {
                            disclaimer_text.push_str(&row.text());
                        }
                        check(r);
                        let visible = r.intersect(clip);
                        for prev in &text {
                            let overlap = prev.intersect(visible);
                            assert!(
                                overlap.width() <= 1. || overlap.height() <= 2.,
                                "{case} overlap {visible:?} and {prev:?}"
                            );
                        }
                        text.push(visible);
                    }
                }
                _ => {}
            }
        }
    }
    // Every page has the red bar, except the ones that only read from the camera.
    assert_eq!(has_disclaimer_bg, warns, "{case} red bottom disclaimer bar");
    assert!(!warns || !disclaimer_text.is_empty(), "{case} disclaimer text in bottom bar");
    picker
}

// Inspect the real painted rectangles. A changing numeric label alone is insufficient.
pub(super) fn meter_fractions(output: &egui::FullOutput, height: f32) -> Vec<f32> {
    let mut tracks = Vec::<(Rect, f32)>::new();
    for item in &output.shapes {
        let Shape::Rect(r) = &item.shape else {
            continue;
        };
        if (r.rect.height() - height).abs() > 0.01 || !item.clip_rect.intersects(r.rect) {
            continue;
        }
        if r.fill == theme::panel_hover() {
            tracks.push((r.rect, 0.));
        } else if let Some((track, fraction)) = tracks.last_mut() {
            if r.rect.min == track.min && r.fill != egui::Color32::TRANSPARENT {
                *fraction = r.rect.width() / track.width();
            }
        }
    }
    tracks.into_iter().map(|(_, f)| f).collect()
}

#[test]
fn live_meters_match_each_pass_and_locale() {
    use crate::sapp_runner::SappJobEvent;
    for language in ["en-US", "zh-CN", "zh-TW", "ja-JP"] {
        let ctx = Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut frame = eframe::Frame::_new_kittest();
        let prefs = UserPrefs {
            language: language.into(),
            reduce_motion: true,
            sapp_backup_dir: "/Studio/Backup".into(),
            ..Default::default()
        };
        let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
        app.sapp_bundle_error = None;
        for (width, height) in [(1024., 720.), (1280., 900.)] {
            let screen = Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(width, height));
            let mut render = |app: &mut RepackerApp| {
                app.sapp_last_port_scan = std::time::Instant::now();
                ctx.run(
                    RawInput {
                        screen_rect: Some(screen),
                        ..Default::default()
                    },
                    |ctx| app.update(ctx, &mut frame),
                )
            };
            let (tx, rx) = mpsc::channel();
            app.sapp_job = Some(SappBackgroundJob::new(SappJobKind::ApplyFlash, rx));
            for (line, expected, active) in [
                ("[BACKUP 128MiB] chunk 2/8", [0.25, 0., 0.], 0),
                (
                    "[stderr] [PROGRESS phase=backup done=4 total=8 detail=chunks]",
                    [0.5, 0., 0.],
                    0,
                ),
                ("[ 1/4] unit 9 [HW VERIFIED]", [1., 0.25, 0.], 1),
                (
                    "[PROGRESS phase=write done=3 total=4 detail=units]",
                    [1., 0.75, 0.],
                    1,
                ),
                ("[POST-VERIFY 128MiB] chunk 3/8", [1., 1., 0.375], 2),
                (
                    "[PROGRESS phase=verify done=6 total=8 detail=bytes]",
                    [1., 1., 0.75],
                    2,
                ),
            ] {
                tx.send(SappJobEvent::Line(line.into())).unwrap();
                for tab in [ActiveTab::SappFlash, ActiveTab::ModStudio] {
                    app.set_tab(tab);
                    let output = render(&mut app);
                    let case = format!("{tab:?} {language} {width} {line}");
                    let wanted = if tab == ActiveTab::SappFlash {
                        &expected[..]
                    } else {
                        &expected[active..=active]
                    };
                    let fills = meter_fractions(&output, 10.);
                    assert_eq!(fills, wanted, "{case}");
                    check_frame(output, screen, &case, true);
                }
            }
            app.sapp_job = None;
            app.set_tab(ActiveTab::BuildEg);
            for custom in [false, true] {
                app.build_fw_custom_eg = custom;
                let (tx, rx) = mpsc::channel();
                let state = if custom {
                    &mut app.eg_build
                } else {
                    &mut app.mod_build
                };
                *state = BuildState {
                    rx: Some(rx),
                    ..Default::default()
                };
                for stage in [SdStage::Read, SdStage::Write, SdStage::Verify] {
                    for n in [1, 3] {
                        tx.send(BuildMessage::Staging(stage, PACKAGE_SIZE as u64 * n / 4))
                            .unwrap();
                        let output = render(&mut app);
                        let case = format!("SD {language} {width} {custom} {stage:?} {n}");
                        for h in [8., 12.] {
                            let fills = meter_fractions(&output, h);
                            if h == 8. && width == 1024. && fills.is_empty() {
                                continue;
                            }
                            assert!(
                                fills.iter().any(|&f| (f - n as f32 / 4.).abs() < 0.001),
                                "{case} {h} {fills:?}"
                            );
                        }
                        check_frame(output, screen, &case, true);
                    }
                }
                app.mod_build = BuildState::default();
                app.eg_build = BuildState::default();
            }
        }
    }
}

#[test]
fn animated_meter_follows_samples_and_stops_at_the_last_count() {
    let ctx = Context::default();
    let mut previous = 0.;
    let mut moving = 0;
    for frame in 0..180 {
        let sample = match frame {
            0..=9 => 0.,
            10..=89 => 0.25,
            _ => 0.75,
        };
        let output = ctx.run(
            RawInput {
                time: Some(frame as f64 / 120.),
                ..Default::default()
            },
            |ctx| {
                egui::CentralPanel::default().show(ctx, |ui| {
                    widgets::stage_progress_bar(ui, "transfer", sample, true, true, false, false);
                    widgets::w2_capacity_meter(ui, 100 + (sample * 100.) as u64, 100, 200);
                });
            },
        );
        for height in [10., 12.] {
            let actual = meter_fractions(&output, height)[0];
            assert!(
                actual <= sample + 0.0001 && actual >= previous - 0.0001,
                "{height} {frame} {actual} vs {sample}"
            );
            if frame == 89 || frame == 179 {
                assert!((actual - sample).abs() < 0.001);
            }
            if height == 10. {
                if actual > previous {
                    moving += 1;
                }
                previous = actual;
            }
        }
    }
    assert!(moving > 10);
}

#[test]
fn unknown_total_moves_only_the_activity_marker() {
    for reduced in [false, true] {
        let ctx = Context::default();
        motion::set_reduce_motion(&ctx, reduced);
        let mut positions = Vec::new();
        for frame in 0..90 {
            let output = ctx.run(
                RawInput {
                    time: Some(frame as f64 / 60.),
                    ..Default::default()
                },
                |ctx| {
                    egui::CentralPanel::default().show(ctx, |ui| {
                        widgets::stage_progress_bar(ui, "probe", 0., true, false, false, false);
                    });
                },
            );
            assert_eq!(meter_fractions(&output, 10.), [0.]);
            for item in &output.shapes {
                if let Shape::Rect(r) = &item.shape {
                    if r.rect.height() == 8.
                        && r.fill == theme::with_alpha(theme::terracotta(), 0.72)
                    {
                        positions.push(r.rect.left());
                    }
                }
            }
        }
        if reduced {
            assert!(positions.is_empty());
        } else {
            assert!(positions.windows(2).any(|p| p[0] != p[1]));
        }
    }
}

// Screen readers and automation press a widget by its ID, so covering it is not enough.
#[test]
fn nothing_behind_a_dialog_can_be_pressed() {
    use egui::accesskit::{Action, ActionRequest, NodeId};
    let ctx = Context::default();
    ctx.enable_accesskit();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut frame = eframe::Frame::_new_kittest();
    let prefs = UserPrefs { language: "en-US".into(), reduce_motion: true, ..Default::default() };
    let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
    app.sapp_bundle_error = None;
    let mut draw = |app: &mut RepackerApp, press: Option<NodeId>| {
        let mut input = RawInput {
            screen_rect: Some(Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.))),
            ..Default::default()
        };
        if let Some(target) = press {
            input.events.push(egui::Event::AccessKitActionRequest(ActionRequest {
                action: Action::Click,
                target,
                data: None,
            }));
        }
        let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
        let update = output.platform_output.accesskit_update.expect("accessibility tree");
        update
            .nodes
            .iter()
            .find(|(_, node)| node.label() == Some("Essentials only"))
            .map(|(id, _)| *id)
    };
    for open in [true, false] {
        app.selected_optional_banks.insert("video-log".into());
        app.agreed = !open;
        app.folder_chosen = !open;
        draw(&mut app, None);
        let button = draw(&mut app, None).expect("preset button");
        draw(&mut app, Some(button));
        draw(&mut app, None);
        assert_eq!(app.selected_optional_banks.contains("video-log"), open, "dialog open: {open}");
    }
}

// A card scrolled under the top bar must not take the mouse click that is meant for the bar.
#[test]
fn the_top_bar_gets_its_clicks_when_the_page_is_scrolled() {
    let ctx = Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut frame = eframe::Frame::_new_kittest();
    let prefs = UserPrefs { language: "en-US".into(), reduce_motion: true, ..Default::default() };
    let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
    app.sapp_bundle_error = None;
    app.agreed = true;
    app.folder_chosen = true;
    let mut run = |app: &mut RepackerApp, events: Vec<egui::Event>| {
        let input = RawInput {
            screen_rect: Some(Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.))),
            events,
            ..Default::default()
        };
        ctx.run(input, |ctx| app.update(ctx, &mut frame))
    };
    let banks = app.selected_optional_banks.clone();
    assert!(!banks.is_empty());
    let mut hidden_cards = 0;
    for offset in (0..1200).step_by(20) {
        app.set_tab(ActiveTab::ModStudio);
        run(&mut app, vec![]);
        let wheel = egui::Event::MouseWheel {
            unit: egui::MouseWheelUnit::Point,
            delta: egui::vec2(0., if offset == 0 { 5000. } else { -20. }),
            modifiers: egui::Modifiers::NONE,
        };
        run(&mut app, vec![egui::Event::PointerMoved(egui::pos2(480., 600.)), wheel]);
        for _ in 0..12 {
            run(&mut app, vec![]);
        }
        let output = run(&mut app, vec![]);
        let text = |label: &str| {
            output.shapes.iter().find_map(|item| match &item.shape {
                Shape::Text(t) if t.galley.text() == label => Some(t.visual_bounding_rect()),
                _ => None,
            })
        };
        let pos = text("AF Models").expect("AF Models in the top bar").center();
        assert!(pos.y < 80., "top bar at {pos:?}");
        hidden_cards += output
            .shapes
            .iter()
            .filter(|s| matches!(&s.shape, Shape::Text(t) if t.visual_bounding_rect().center().y < 70.
                && !s.clip_rect.contains(t.visual_bounding_rect().center())))
            .count();
        for pressed in [true, false] {
            run(
                &mut app,
                vec![
                    egui::Event::PointerMoved(pos),
                    egui::Event::PointerButton {
                        pos,
                        button: egui::PointerButton::Primary,
                        pressed,
                        modifiers: egui::Modifiers::NONE,
                    },
                ],
            );
        }
        assert_eq!(app.selected_optional_banks, banks, "a hidden card took the click at {offset}");
        assert_eq!(app.tab, ActiveTab::AfModels, "the bar missed the click at {offset}");
    }
    eprintln!("texts under the bar: {hidden_cards}");
}

/// The result line appears above the field while somebody types; the field must keep the cursor.
#[test]
fn the_sha_field_keeps_the_cursor_while_typing() {
    let ctx = Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut frame = eframe::Frame::_new_kittest();
    let prefs = UserPrefs { language: "en-US".into(), reduce_motion: true, ..Default::default() };
    let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
    app.sapp_bundle_error = None;
    let wanted = zf_repacker_core::constants::STOCK_EG_SHA256;
    app.sha_check = Some(ShaCheck {
        path: "eg2110_030100.bi".into(),
        result: Some(Ok(wanted.into())),
        expected: String::new(),
    });
    let mut draw = |app: &mut RepackerApp, events: Vec<egui::Event>| {
        let input = RawInput {
            screen_rect: Some(Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.))),
            events,
            ..Default::default()
        };
        let _ = ctx.run(input, |ctx| app.update(ctx, &mut frame));
    };
    for _ in 0..3 {
        draw(&mut app, vec![]);
    }
    // Tab moves to the field; every further character arrives in its own frame.
    let tab = egui::Event::Key {
        key: egui::Key::Tab,
        physical_key: None,
        pressed: true,
        repeat: false,
        modifiers: egui::Modifiers::NONE,
    };
    for _ in 0..4 {
        draw(&mut app, vec![tab.clone()]);
        draw(&mut app, vec![egui::Event::Text("0".into())]);
        if !app.sha_check.as_ref().unwrap().expected.is_empty() {
            break;
        }
    }
    for c in wanted.chars().skip(1) {
        draw(&mut app, vec![egui::Event::Text(c.into())]);
    }
    assert_eq!(app.sha_check.as_ref().unwrap().expected, wanted);
}

// The newest line stays in view, however many lines arrive at once and whatever the window does.
#[test]
fn the_live_log_follows_the_newest_line() {
    fn bottom_of(shape: &Shape, text: &str) -> Option<f32> {
        match shape {
            Shape::Text(t) if t.galley.text().contains(text) => Some(t.pos.y + t.galley.size().y),
            Shape::Vec(v) => v.iter().find_map(|s| bottom_of(s, text)),
            _ => None,
        }
    }
    let ctx = Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut frame = eframe::Frame::_new_kittest();
    let prefs = UserPrefs { language: "en-US".into(), reduce_motion: true, ..Default::default() };
    let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
    app.set_tab(ActiveTab::SappFlash);
    app.preview_usb("writing");
    let mut count = 0;
    for step in 0..120 {
        let height = if step % 40 < 20 { 900. } else { 760. };
        let new = [0, 1, 1, 2, 30, 0][step % 6];
        for _ in 0..new {
            count += 1;
            app.sapp_job.as_mut().unwrap().log_lines.push(format!("line number {count} end"));
        }
        let mut seen = None;
        // egui needs one more frame to move to lines it did not know yet.
        for _ in 0..2 {
            let input = RawInput {
                screen_rect: Some(Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., height))),
                ..Default::default()
            };
            let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
            seen = output.shapes.iter().find_map(|s| {
                let bottom = bottom_of(&s.shape, &format!("line number {count} end"))?;
                Some((bottom, s.clip_rect.bottom()))
            });
        }
        if count > 0 && step > 2 {
            let (bottom, clip) = seen.unwrap_or_else(|| panic!("step {step}: line {count} is not drawn"));
            assert!(bottom <= clip + 1., "step {step}: line {count} ends at {bottom}, view at {clip}");
        }
    }
}

#[test]
fn wifi_region_is_off_until_the_user_turns_it_on() {
    let start = |json: &str| {
        let cc = eframe::CreationContext::_new_kittest(Context::default());
        RepackerApp::from_prefs(&cc, serde_json::from_str(json).unwrap(), vec![], vec![])
    };
    // A first start, settings from an older version, and settings with a region that does not exist.
    for json in [
        "{}",
        r#"{"selected_optional_banks": ["video-log"], "known_optional_banks": ["video-log"]}"#,
        r#"{"wifi_region": "11-13"}"#,
    ] {
        let app = start(json);
        assert!(!app.wifi_region_on && app.wifi_region == "4-6", "{json}");
        assert_eq!(app.active_wifi_region(), None);
        assert!(app.resolve_current_banks().unwrap().wifi_region.is_none());
    }
    // All mod banks together are still the official release.
    assert!(start("{}").resolve_current_banks().unwrap().all_banks_selected);
    let on = start(r#"{"wifi_region_on": true, "wifi_region": "14-16"}"#);
    assert_eq!(on.active_wifi_region().as_deref(), Some("14-16"));
    assert!(!on.resolve_current_banks().unwrap().all_banks_selected);
}

#[test]
fn wifi_region_help_pages_exist() {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
    for language in ["en-US", "zh-CN", "zh-TW", "ja-JP"] {
        theme::locale::init(&Context::default(), language);
        let page = theme::locale::wifi_region_help();
        let file = page.strip_prefix("https://github.com/QHXWL/zf-mods/blob/main/").unwrap();
        assert!(root.join(file).is_file(), "{language}: {file}");
        assert_eq!(file.contains("zh-CN"), language.starts_with("zh"));
    }
    theme::locale::init(&Context::default(), "en-US");
}

fn all_texts(shape: &Shape, clip: Rect, out: &mut Vec<(String, Rect, Rect)>) {
    match shape {
        Shape::Text(t) => out.push((t.galley.text().into(), t.visual_bounding_rect(), clip)),
        Shape::Vec(shapes) => shapes.iter().for_each(|s| all_texts(s, clip, out)),
        _ => {}
    }
}

// Every list on small screens and with large text: all entries, or a scroll bar that can be seen.
#[test]
fn open_lists_show_every_entry_or_a_scroll_bar() {
    let regions = ["4-6", "1-3", "20-22", "17-19", "25", "23-24", "8-10", "14-16", "7"].map(String::from);
    for language in ["en-US", "zh-CN", "zh-TW", "ja-JP"] {
        for (pixels, scale) in [([1024., 720.], 1.), ([1024., 720.], 2.), ([1366., 768.], 1.), ([1366., 768.], 2.)] {
            // The task bar takes 48 points.
            let (size, _) = crate::platform::fit_window(pixels[0] / scale, pixels[1] / scale - 48.);
            let zoom = (size[0] / 1024.).min(size[1] / 720.).min(1.);
            let screen = Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(size[0], size[1]) / zoom);
            for list in ["language", "tools", "wifi", "drives", "backups"] {
                let ctx = Context::default();
                let cc = eframe::CreationContext::_new_kittest(ctx.clone());
                let mut frame = eframe::Frame::_new_kittest();
                let prefs = UserPrefs {
                    language: language.into(),
                    reduce_motion: true,
                    wifi_region_on: true,
                    ..Default::default()
                };
                let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
                app.sapp_bundle_error = None;
                app.agreed = true;
                app.folder_chosen = true;
                app.detected_volumes = (0..12)
                    .map(|n| DetectedVolume {
                        name: format!("CARD{n:02}"),
                        drive_name: "Reader".into(),
                        capacity_bytes: 64_000_000_000,
                        capacity_display: "64 GB".into(),
                        drive_type: DriveKind::SdCard,
                        protocol: "USB".into(),
                        path: format!("/card{n:02}").into(),
                        is_nikon_hint: false,
                        mount_id: None,
                    })
                    .collect();
                let (button, entries): (&str, Vec<String>) = match list {
                    "language" => {
                        let names = ["English (US)", "简体中文", "繁體中文", "日本語"];
                        let own = ["en-US", "zh-CN", "zh-TW", "ja-JP"].iter().position(|l| *l == language).unwrap();
                        (names[own], names.map(String::from).to_vec())
                    }
                    "tools" => (
                        t("Tools ▼"),
                        [
                            "Auto-Find Local Files",
                            "Recovery · Restore firmware (EG)…",
                            "Advanced recovery (SNOR + EG)…",
                            "Open Backup Folder",
                            "Check a file (SHA-256)…",
                            "Format a card back to GPT…",
                            "Refresh USB SAPP Ports",
                            "Disable Reduce Motion",
                        ]
                        .map(|e| t(e).to_string())
                        .to_vec(),
                    ),
                    "wifi" => ("4-6", regions.to_vec()),
                    "drives" => {
                        app.set_tab(ActiveTab::BuildEg);
                        let mut rows = vec![t("None (Save to disk only)").to_string()];
                        rows.extend((0..12).map(|n| format!("CARD{n:02} · 64 GB")));
                        (t("Save to disk only"), rows)
                    }
                    _ => {
                        app.set_tab(ActiveTab::SappFlash);
                        app.preview_usb("recovery");
                        app.sapp_images = (0..20)
                            .map(|n| EgSource { path: format!("backup-{n:02}.bin").into(), expected: None, capture: None })
                            .collect();
                        (t("Choose backup EG…"), (0..20).map(|n| format!("backup-{n:02}.bin")).collect())
                    }
                };
                let case = format!("{language} {pixels:?} @{scale} {list}");
                let mut run = |events: Vec<egui::Event>| {
                    app.sapp_last_port_scan = std::time::Instant::now();
                    let mut input = RawInput { screen_rect: Some(screen), events, ..Default::default() };
                    input.viewports.get_mut(&ViewportId::ROOT).unwrap().native_pixels_per_point = Some(scale * zoom);
                    let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
                    let mut texts = Vec::new();
                    output.shapes.iter().for_each(|s| all_texts(&s.shape, s.clip_rect.intersect(screen), &mut texts));
                    (output, texts)
                };
                // Scroll the page until the list is in view, then press it.
                let mut found = None;
                for _ in 0..80 {
                    let (_, texts) = run(vec![]);
                    found = texts
                        .iter()
                        .find(|(text, r, clip)| text == button && clip.contains_rect(*r))
                        .map(|(_, r, _)| r.center());
                    if found.is_some() {
                        break;
                    }
                    run(vec![
                        egui::Event::PointerMoved(egui::pos2(200., screen.center().y)),
                        egui::Event::MouseWheel {
                            unit: egui::MouseWheelUnit::Point,
                            delta: egui::vec2(0., -40.),
                            modifiers: egui::Modifiers::NONE,
                        },
                    ]);
                }
                let pos = found.unwrap_or_else(|| panic!("{case}: no list"));
                for pressed in [true, false] {
                    run(vec![
                        egui::Event::PointerMoved(pos),
                        egui::Event::PointerButton {
                            pos,
                            button: egui::PointerButton::Primary,
                            pressed,
                            modifiers: egui::Modifiers::NONE,
                        },
                    ]);
                }
                run(vec![]);
                let (output, texts) = run(vec![]);
                let rows: Vec<_> = entries
                    .iter()
                    .filter_map(|entry| {
                        // The closed list itself shows one entry, too. The open list is drawn later.
                        let (_, r, clip) = texts.iter().rev().find(|(text, ..)| text.contains(entry.as_str()))?;
                        clip.expand(0.5).contains_rect(*r).then_some((*r, *clip))
                    })
                    .collect();
                assert!(rows.windows(2).all(|r| r[0].0.top() < r[1].0.top()), "{case}: order");
                let Some((_, view)) = rows.first() else {
                    panic!("{case}: the list did not open");
                };
                let bar = output.shapes.iter().any(|s| {
                    matches!(&s.shape, Shape::Rect(r) if r.rect.width() <= 8. && r.rect.height() >= 12.
                        && r.rect.height() < view.height() && r.fill.a() >= 80
                        && view.expand(12.).contains_rect(r.rect) && s.clip_rect.contains_rect(r.rect))
                });
                assert!(
                    rows.len() == entries.len() || bar,
                    "{case}: {} of {} entries, and no scroll bar",
                    rows.len(),
                    entries.len()
                );
                if matches!(list, "wifi" | "language" | "tools") {
                    assert_eq!(rows.len(), entries.len(), "{case}");
                }
            }
        }
    }
}

// The window lies inside the work area, and the page never gets less room than these tests use.
#[test]
fn the_first_window_fits_small_screens() {
    for (w, h, scale) in [
        (1024., 720., 1.), (1024., 720., 2.), (1366., 768., 1.), (1366., 768., 1.5), (1366., 768., 2.),
        (1920., 1080., 1.), (1920., 1080., 1.5), (2880., 1800., 2.),
    ] {
        let (work_w, work_h) = (w / scale, h / scale - 48.);
        let (size, min) = crate::platform::fit_window(work_w, work_h);
        // The title bar needs 32 points.
        assert!(size[0] <= work_w && size[1] + 32. <= work_h, "{w}x{h} @{scale}: {size:?} in {work_w}x{work_h}");
        assert!(min[0] <= size[0] && min[1] <= size[1]);
    }
}

// The user can make the window smaller at any time, or move it to a screen with larger text.
#[test]
fn pages_shrink_with_the_window_instead_of_being_cut_off() {
    let ctx = Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut frame = eframe::Frame::_new_kittest();
    let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
    let mut run = |w: f32, h: f32| {
        for _ in 0..3 {
            let screen_rect = Some(Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(w, h) / ctx.zoom_factor()));
            let _ = ctx.run(RawInput { screen_rect, ..Default::default() }, |ctx| app.update(ctx, &mut frame));
        }
        (ctx.zoom_factor(), ctx.screen_rect().size())
    };
    assert_eq!(run(1280., 900.).0, 1.);
    for (w, h) in SMALL_WINDOWS.into_iter().chain([(1280., 450.), (640., 900.), (642., 288.)]) {
        let (zoom, page) = run(w, h);
        assert!(page.x >= 1021. && page.y >= 718., "{w}x{h}: zoom {zoom}, page {page:?}");
    }
    assert_eq!(run(1280., 900.).0, 1.);
    assert_eq!(run(0., 0.).0, 1., "minimized");
    // Larger text by hand is limited to what fits, and comes back in a large window.
    ctx.set_zoom_factor(1.5);
    assert_eq!(run(1920., 1200.).0, 1.5);
    assert!(run(1280., 900.).0 <= 1.25);
    assert_eq!(run(1920., 1200.).0, 1.5);
    ctx.set_zoom_factor(0.9);
    assert_eq!(run(1920., 1200.).0, 0.9);
}
