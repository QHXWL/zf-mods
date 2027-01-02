use crate::theme::locale::{fill, known, t};
use eframe::egui::{self, Frame, Margin, RichText, Stroke, Ui};

use crate::app::{BackupAge, RepackerApp, ShaCheck, UsbStep};
use crate::prefs::portable_path;
use crate::sapp_guard::{
    checksum_erased, Review, Trailer, HALF_SETTINGS, MODEL_LOST, UNCLEAR_SETTINGS, UNPROVEN_MODEL,
};
use crate::sapp_runner::{SappBackgroundJob, SappJobKind};
use crate::theme::{self, StatusTone};
use crate::views::shared;
use crate::widgets;
use zf_repacker_core::sd::{BootCard, CardFormat, CardProblem};

const ABOUT_SAPP: &str = "SAPP is made by AnyZcam (ZFlashCore, CC BY-NC-SA 4.0, free, non-commercial). It is an independent project and not affiliated with Nikon. It starts through the camera's own service start mode and comes without any warranty. A failed write can potentially brick the camera and may void its warranty.";

const NEEDS_BACKUP: &str = "Recovery only works if you already have a backup or a dump of the EG firmware, from this Zf or from another Zf with the same firmware version.";

/// Short text on a card. Titles ask, these lines answer.
fn lines(ui: &mut Ui, texts: &[&'static str]) {
    for text in texts {
        ui.add(egui::Label::new(RichText::new(t(text)).font(theme::font_body())).wrap());
    }
}

fn quiet(ui: &mut Ui, text: &str) {
    ui.add(
        egui::Label::new(
            RichText::new(text)
                .font(theme::font_body_sm())
                .color(theme::graphite()),
        )
        .wrap(),
    );
}

fn note(ui: &mut Ui, color: egui::Color32, text: &str) {
    ui.add(egui::Label::new(RichText::new(text).color(color)).wrap());
}

fn done(ui: &mut Ui, text: &str) {
    ui.horizontal_top(|ui| {
        ui.label(RichText::new("✓").color(theme::verify_pass()));
        ui.add(egui::Label::new(text).wrap());
    });
}

fn card(ui: &mut Ui, title: &str, body: impl FnOnce(&mut Ui)) {
    widgets::flat_panel(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.label(
            RichText::new(title)
                .font(theme::font_title())
                .color(theme::engrave()),
        );
        body(ui);
    });
}

/// Where the user is inside the current entry of the top bar.
fn overview(app: &mut RepackerApp, ui: &mut Ui) {
    ui.horizontal_wrapped(|ui| {
        for (i, &step) in app.sub_steps().iter().enumerate() {
            let label = if app.step_done(step) {
                format!("✓  {}", t(step.label()))
            } else {
                format!("{}  {}", i + 1, t(step.label()))
            };
            ui.add_enabled_ui(app.step_open(step), |ui| {
                if widgets::chip_button(ui, &label, app.usb_step == step)
                    .on_disabled_hover_text(t("Finish the step before this one first."))
                    .clicked()
                {
                    app.usb_step = step;
                }
            });
        }
    });
}

fn card_step(app: &mut RepackerApp, ui: &mut Ui) {
    card(ui, t("Prepare a memory card"), |ui| {
        lines(ui, &["The camera starts a small service program, SAPP, from an SD card. Use a card that was just formatted."]);
        shared::drive_choices(app, ui, true);
        ui.horizontal_wrapped(|ui| {
            if widgets::chip_button(ui, t("Refresh Drives"), false).clicked() {
                app.refresh_sd_volumes();
            }
            if app.selected_sd_volume().is_none() {
                quiet(ui, t("Insert an SD card, choose Refresh Drives, then click your card."));
            }
        });
        app.check_selected_card();
        if app.selected_sd_volume().is_some() {
            if let Some((_, state)) = &app.sapp_card {
                card_check(ui, state);
            }
        }
        if app.card_format.is_some() {
            ui.horizontal(|ui| {
                ui.spinner();
                ui.label(t("Formatting the card. Do not remove it."));
            });
        }
    });
    widgets::disclosure(ui, "sapp_about", t("About SAPP"), |ui| {
        quiet(ui, t(ABOUT_SAPP));
        quiet(ui, t("SAPP is ready to use. You do not need to rebuild it for recovery."));
        quiet(ui, t("Bundled SAPPLED.BIN: ZFlashCore v0.2.1 (--dev-extract, PAYLOAD_DEV_EXTRACT=1) · enables fast unit-diff writes & 128 MiB NOR readback"));
        let link = ui.hyperlink_to(
            t("AnyZcam/ZFlashCore  ↗"),
            "https://github.com/AnyZcam/ZFlashCore",
        );
        widgets::feedback(ui, &link);
    });
}

fn connect_step(app: &mut RepackerApp, ui: &mut Ui) {
    if app.write_open {
        card(ui, t("A write is not confirmed. Look at the green lamp first."), |ui| {
            note(ui, theme::verify_fail(), t("2 or 3 blinks: the camera is still in SAPP. Leave it on and only check the connection below."));
            note(ui, theme::verify_fail(), t("5 blinks: it is still working. Wait, and do not touch the battery or the cable. If the cable is already out, plug it back in."));
            lines(ui, &["The start steps are only for a camera that is off, that repeats one long and many short blinks, or that does not answer over USB and does not show 5 blinks."]);
        });
    }
    card(ui, t("Start SAPP and connect the camera"), |ui| {
        lines(
            ui,
            &[
                "1. Eject the card. Put it in the camera's SD slot, not the microSD slot.",
                "2. Switch the camera off. Hold i + Delete + OK, switch it on, and keep holding for 2 to 5 seconds.",
                "3. The screen stays dark and the green card lamp blinks. Connect USB-C within 30 seconds.",
            ],
        );
        #[cfg(target_os = "macos")]
        if app.selected_sd_volume().is_some_and(|v| v.drive_type.is_sd_card())
            && widgets::chip_button(ui, t("Eject the card"), false).clicked()
        {
            app.eject_card();
        }
    });
    card(ui, t("What the green lamp means"), |ui| {
        egui::Grid::new("sapp_lamp")
            .num_columns(2)
            .spacing([18., 7.])
            .show(ui, |ui| {
                for (blink, meaning) in [
                    ("Fast flicker", "SAPP is starting"),
                    ("2 blinks, pause", "Ready. Connect USB-C"),
                    ("3 blinks, pause", "Connected and idle"),
                    ("5 blinks, pause", "Working, or just connected. Wait, do not touch the battery"),
                    ("1 long, many short", "If it repeats, SAPP has stopped. Now it is safe to unplug USB, take the battery out for 10 seconds and start SAPP again. The short blinks are an error code, see the guide"),
                    ("Picture on the screen", "SAPP did not start. Check the slot, the buttons and the card"),
                ] {
                    ui.label(RichText::new(t(blink)).font(theme::font_body_sm()));
                    quiet(ui, t(meaning));
                    ui.end_row();
                }
            });
    });
    widgets::disclosure(ui, "manual_port", t("Manual USB port"), |ui| {
        let mut selected = None;
        for port in &app.sapp_detected_ports {
            if ui
                .selectable_label(app.selected_tty() == Some(port), port)
                .clicked()
            {
                selected = Some(port.clone());
            }
        }
        if let Some(port) = selected {
            app.sapp_tty_override = port;
            app.reset_probe();
        }
        if ui
            .add(
                egui::TextEdit::singleline(&mut app.sapp_tty_override).id_salt("tty_override")
                    .hint_text(t("auto-detect (macOS / Linux / Windows)"))
                    .desired_width(240.0)
                    .font(theme::font_mono_sm()),
            )
            .changed()
        {
            app.reset_probe();
        }
    });
}

fn sha_link(app: &mut RepackerApp, ui: &mut Ui) {
    if widgets::chip_button(ui, t("Check a file (SHA-256)…"), false).clicked() {
        app.sha_check = Some(ShaCheck::default());
    }
}

/// Optional check of the file that was just chosen.
fn sha_of(app: &mut RepackerApp, ui: &mut Ui, path: &std::path::Path) {
    if widgets::chip_button(ui, t("Check its SHA-256 (optional)"), false).clicked() {
        app.sha_check = Some(ShaCheck::of(path));
    }
}

fn backup_step(app: &mut RepackerApp, ui: &mut Ui) {
    if !app.camera_works {
        card(ui, t("Is your camera fully working?"), |ui| {
            lines(
                ui,
                &[
                    "The backup should come from a camera that starts, takes pictures and shows its menus as usual. Then it can bring the camera back later.",
                    "If the camera does not work, go to Recovery. For that you need an earlier backup.",
                ],
            );
        });
        return;
    }
    card(ui, t("Back up your camera"), |ui| {
        lines(ui, &["The app saves the whole camera flash to your computer. After that it reads the camera again and compares every byte. Build / Flash only appears in the top bar after both steps are done."]);
        for part in [
            "BL: the bootloader. It is saved, but the app never writes it.",
            "EG: the firmware.",
            "SNOR: the settings and the factory calibration of this camera.",
            "One complete copy of everything, and SHA256.json, which says what each file is.",
        ] {
            quiet(ui, &format!("•  {}", t(part)));
        }
        backup_folder(app, ui);
    });
    sha_link(app, ui);
}

fn verify_step(app: &mut RepackerApp, ui: &mut Ui) {
    let Some(backup) = app.sapp_backup.clone() else {
        return;
    };
    card(ui, t("Compare the backup with the camera"), |ui| {
        lines(ui, &["The app reads the whole camera a second time and compares it with the saved file, byte by byte. You can only write to the camera if both are identical."]);
        done(ui, t("The whole camera flash is saved: BL, EG and SNOR (128 MiB)."));
        done(ui, t("This app checked every saved file."));
        if !app.sapp_verified {
            quiet(ui, &portable_path(&backup.dir));
            return;
        }
        done(ui, t("The second read is identical: 134,217,728 of 134,217,728 bytes."));
        if backup.stock {
            done(ui, t("The backup holds Nikon's original C 3.01."));
            note(ui, theme::engrave(), t("This is your way back to Nikon's firmware. Copy this folder to a second drive and never delete it."));
        } else {
            let version = backup.version.as_deref().unwrap_or("?");
            done(ui, &fill("The saved firmware (EG) is valid. Version {}.", &[&version]));
            let text = if backup.takes_mods() {
                "It holds mods. The app can still install another version from it, or rebuild Nikon's original in Recovery. Keep your first backup as well."
            } else {
                "The backup is complete. To install the mods, first update the camera to C 3.01 with Nikon's file, then back up again."
            };
            ui.add(egui::Label::new(t(text)).wrap());
        }
        ui.horizontal_wrapped(|ui| {
            if widgets::chip_button(ui, t("Open Backup Folder"), false).clicked() {
                crate::platform::reveal(&backup.dir);
            }
            quiet(ui, &portable_path(&backup.dir));
        });
    });
    sha_link(app, ui);
}

/// The same button on every page where a person looks for a backup.
fn open_backup_folder(app: &RepackerApp, ui: &mut Ui) {
    if widgets::chip_button(ui, t("Open Backup Folder"), false).clicked() {
        app.reveal_backups();
    }
}

fn backup_folder(app: &mut RepackerApp, ui: &mut Ui) {
    ui.horizontal_wrapped(|ui| {
        ui.label(t("Folder for all files"));
        ui.add(
            egui::Label::new(RichText::new(&app.sapp_backup_dir).font(theme::font_mono_sm())).wrap(),
        );
    });
    ui.horizontal_wrapped(|ui| {
        open_backup_folder(app, ui);
        if widgets::chip_button(ui, t("Change folder…"), false).clicked() {
            if let Some(dir) = rfd::FileDialog::new()
                .set_title(t("Choose one folder for all files"))
                .pick_folder()
            {
                app.set_backup_folder(&dir);
            }
        }
    });
}

fn pick_result(app: &RepackerApp, ui: &mut Ui) {
    if let Some((ok, text)) = &app.sapp_pick {
        note(
            ui,
            if *ok {
                theme::verify_pass()
            } else {
                theme::verify_fail()
            },
            text,
        );
    }
}

/// Nikon's original cannot be rebuilt from this file, so the user has to provide it.
pub fn unusable_eg(app: &mut RepackerApp, ctx: &egui::Context) {
    let Some((path, reason)) = app.unusable_eg.clone() else {
        return;
    };
    let model_lost = reason == MODEL_LOST;
    let unproven = model_lost && !app.sapp_recovery_mode && checksum_erased(&path);
    let can_keep = model_lost && !app.sapp_recovery_mode && !unproven;
    let (mut close, mut stock, mut keep) = (false, false, false);
    let modal = widgets::dialog(ctx, egui::Id::new("unusable_eg"), 640., |ui| {
        ui.label(
            RichText::new(t(if model_lost {
                "Nikon's AF model cannot be restored"
            } else {
                "The app needs Nikon's original C 3.01"
            }))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        note(ui, theme::verify_fail(), t(reason));
        quiet(ui, &portable_path(&path));
        if unproven {
            note(ui, theme::verify_warn(), t(UNPROVEN_MODEL));
        }
        let mut way = 0;
        let mut title = |ui: &mut Ui, text| {
            way += 1;
            ui.label(RichText::new(fill("Way {}: {}", &[&way, &t(text)])).font(theme::font_button()));
        };
        if can_keep {
            title(ui, "switch to “Do not touch it”");
            lines(ui, &["The AF model in the camera stays, and all other mods are installed. Another AF model cannot be written here, because every AF model of the app is based on Nikon's original."]);
        }
        title(ui, "install Nikon's C 3.01 on the camera first");
        if !app.write_open {
            lines(ui, &[GO_BACK_FIRST]);
        }
        lines(ui, &["Put Nikon's unmodified Z_f_0301.bin on an SD card that was formatted in this app, or on the computer as exFAT with Master Boot Record. Turn the photo/video lever to photo. On the camera, choose Setup menu → Firmware version → Update. Then make a new backup here."]);
        title(ui, "choose a file with the original C 3.01 EG");
        lines(ui, &["This can be eg2110_030100.bi, or nor-full-128m.bin from a backup made with Nikon's firmware. The app accepts it only if its EG has exactly this SHA-256:"]);
        ui.add(
            egui::Label::new(
                RichText::new(zf_repacker_core::constants::STOCK_EG_SHA256).font(theme::font_mono_sm()),
            )
            .wrap(),
        );
        ui.horizontal_wrapped(|ui| {
            close = widgets::outline_cta(ui, t("Close"), true).clicked();
            if can_keep {
                keep = widgets::outline_cta(ui, t("Do not touch it"), true).clicked();
            }
            stock = widgets::primary_shutter_cta(ui, t("Choose the original C 3.01…"), true).clicked();
        });
    });
    if close || modal.should_close() {
        app.unusable_eg = None;
    } else if keep {
        app.unusable_eg = None;
        app.choose_unknown_models(true);
    } else if stock {
        let file = rfd::FileDialog::new()
            .add_filter(t("EG / NOR binary"), &["bin", "bi", "eg", "BIN"])
            .pick_file();
        if let Some(file) = file {
            app.pick_original(&file);
        }
    }
}

fn write_step(app: &mut RepackerApp, ui: &mut Ui) {
    if app.write_finished() {
        let title = if app.settings_open.is_some() {
            "The firmware is complete. The settings are not confirmed."
        } else if app.outside_differs {
            "The firmware is complete. Another area may still differ."
        } else {
            "Done. The new firmware is on the camera."
        };
        card(ui, t(title), |ui| {
            if app.settings_open.is_some() {
                note(ui, theme::verify_fail(), t(SETTINGS_LEFT));
                note(ui, theme::verify_fail(), t(STAY_IN_SAPP));
                return;
            }
            if app.outside_differs {
                note(ui, theme::verify_warn(), t(OUTSIDE_LEFT));
            } else {
                done(ui, t("The camera was read again and matches."));
            }
            lines(
                ui,
                &[
                    "1. Unplug USB-C.",
                    "2. Take the battery out and put it back in.",
                    "3. Turn the photo/video lever to photo. Switch the camera on without holding any buttons.",
                    "4. Test the camera before you use it for anything important.",
                ],
            );
            quiet(ui, t("Keep the card with SAPPLED.BIN. It is your recovery card."));
            if app.sapp_job.as_ref().is_some_and(|j| j.files_not_saved) {
                note(ui, theme::verify_warn(), t("The backup folder could not be reached during the write, so this check saved no files there."));
            }
            open_backup_folder(app, ui);
        });
        return;
    }
    let differs = app.sapp_job.as_ref().is_some_and(SappBackgroundJob::final_difference);
    if app.write_failed() && app.recheck.is_some() && !differs {
        card(ui, t("Everything was written. Only the final check is missing."), |ui| {
            note(ui, theme::verify_warn(), t("Do not start the camera normally yet."));
            lines(ui, &["Leave the camera on in SAPP. While the green lamp shows 5 blinks, wait. With 2 or 3 blinks, connect the cable directly, without a hub, and choose Check again. If it finds a difference, restore a saved firmware from there.", FAULT]);
        });
        return;
    }
    if app.write_failed() {
        let job = app.sapp_job.as_ref();
        let settings = job.is_some_and(SappBackgroundJob::settings_differ);
        let outside = job.is_some_and(SappBackgroundJob::outside_differs);
        let title = if settings {
            "The settings may be wrong."
        } else if outside {
            "An area outside the firmware differs."
        } else if differs {
            "The camera differs from the new firmware."
        } else if job.is_some_and(SappBackgroundJob::all_written) {
            "Everything was written. Only the final check is missing."
        } else {
            "The write did not finish."
        };
        let next = if app.recheck.is_some() {
            "Choose Check again. It only reads the camera and compares it with the new firmware. If it finds a difference again, restore a saved firmware from there."
        } else {
            "Choose Start recovery. The app connects again and writes a saved firmware back."
        };
        card(ui, t(title), |ui| {
            note(ui, theme::verify_fail(), t(STAY_IN_SAPP));
            settings_hint(app, ui);
            lines(ui, &[next]);
            if outside && settings {
                lines(ui, &["An area outside the firmware differs."]);
            }
            if outside {
                lines(ui, &["Recovery writes the firmware again, but not that area."]);
            }
            // SAPP has just answered, so nothing here speaks of a restart.
            if !differs {
                lines(ui, &[FAULT]);
            }
            use_zflashkit(app, ui);
        });
        return;
    }
    if app.sapp_recovery_mode {
        recovery_source(app, ui);
        if app.snor_mode {
            // Settings are always written block by block.
            snor_source(app, ui);
            return;
        }
    } else {
        stock_source(app, ui);
    }
    quiet(ui, t("The app reads the whole firmware, but writes only the blocks that differ. It checks every block right after writing it."));
}

fn stock_source(app: &mut RepackerApp, ui: &mut Ui) {
    card(ui, t("Choose the starting point"), |ui| {
        lines(ui, &["The app adds your mods to Nikon's original C 3.01 firmware. A backup of any Zf with C 3.01 works if Nikon's original can be rebuilt from it; the app checks this. It may already have mods, also from other authors."]);
        match app.stock_source() {
            Some(stock) if stock.path.is_file() => {
                done(ui, t("Starting firmware found. It is checked again before use."));
                if app.starts_from_modded_backup() {
                    ui.add(egui::Label::new(t("This is the backup you just made. The app takes the installed mods out, rebuilds Nikon's original and checks its SHA-256. Only then it adds the new mods.")).wrap());
                }
                quiet(ui, &portable_path(&stock.path));
                sha_of(app, ui, &stock.path);
            }
            Some(stock) => {
                note(ui, theme::verify_fail(), t("Missing file"));
                quiet(ui, &portable_path(&stock.path));
            }
            None => note(ui, theme::verify_warn(), t("No starting firmware found. Choose nor-full-128m.bin from a backup with C 3.01, or eg2110_030100.bi.")),
        }
        pick_result(app, ui);
        unknown_models(app, ui);
        ui.horizontal_wrapped(|ui| {
            if widgets::secondary_button(ui, t("Choose another file…"), true).clicked() {
                if let Some(path) = rfd::FileDialog::new()
                    .set_title(t("Choose another file…"))
                    .add_filter(t("EG / NOR binary"), &["bin", "bi", "eg"])
                    .pick_file()
                {
                    app.pick_eg(&path);
                }
            }
            if !app.sapp_stock_eg_path.is_empty()
                && widgets::chip_button(ui, t("Use the file found by the app"), false).clicked()
            {
                app.select_stock_source(None);
                app.sapp_pick = None;
            }
            open_backup_folder(app, ui);
        });
        ui.horizontal_wrapped(|ui| {
            ui.label(t("Version number shown by the camera"));
            for version in ["03.01.00", "03.01.02"] {
                if widgets::chip_button(ui, version, app.sapp_eg_version == version).clicked() {
                    app.sapp_eg_version = version.into();
                    app.invalidate_review();
                    app.mark_prefs_changed();
                }
            }
        });
    });
}

/// AF models from someone else: warn, and let the user decide. The installation goes on either way.
fn unknown_models(app: &mut RepackerApp, ui: &mut Ui) {
    if app.unknown_models().is_empty() {
        return;
    }
    let names = app.unknown_models().join(", ");
    // Keeping it would copy bytes that no checksum proves.
    let unproven = app.stock_source().is_some_and(|s| checksum_erased(&s.path));
    if unproven && app.keep_unknown_models {
        app.choose_unknown_models(false);
    }
    note(ui, theme::verify_warn(), &fill("Warning: the camera holds an AF model that is not from zf-mods: {}. You can continue. Choose what happens to it:", &[&names]));
    ui.horizontal_wrapped(|ui| {
        for (keep, label) in [
            (false, "Overwrite it with the AF models of this app"),
            (true, "Do not touch it"),
        ] {
            if !(keep && unproven)
                && widgets::chip_button(ui, t(label), app.keep_unknown_models == keep).clicked()
                && app.keep_unknown_models != keep
            {
                app.choose_unknown_models(keep);
            }
        }
    });
    if unproven {
        quiet(ui, t(UNPROVEN_MODEL));
    }
    quiet(ui, t(if app.keep_unknown_models {
        "It stays exactly as it is. The author of zf-mods has not tested it. All other mods are installed."
    } else {
        "The app writes the AF model that you chose in step 2. If you chose Nikon's there, or no AF models at all, Nikon's original comes back."
    }));
}

/// The settings to change before an older firmware goes back. Only for a camera that works.
const GO_BACK_FIRST: &str = "If the camera still works: first set Video file type to H.264 or H.265, Image area to FX for photo and video, and d6 Shutter type to anything but Electronic shutter. Turn the lever to photo and switch off normally.";

/// The way back when this app fails. ZFlashKit writes firmware only, no settings.
fn use_zflashkit(app: &RepackerApp, ui: &mut Ui) {
    // After a stopped advanced recovery it would leave the settings half-written. An older note
    // does not say whether it was one.
    if app.settings_open.is_some() || app.older_note.is_some() {
        return;
    }
    quiet(ui, t("If this app fails, use the ZFlashKit app. Give it eg-live-before.bin from your backup folder."));
    let link = ui.hyperlink_to(t("AnyZcam/ZFlashKit  ↗"), "https://github.com/AnyZcam/ZFlashKit");
    widgets::feedback(ui, &link);
}

fn recovery_source(app: &mut RepackerApp, ui: &mut Ui) {
    card(ui, t("Which firmware should go back?"), |ui| {
        if !app.snor_mode {
            note(ui, theme::verify_fail(), t(NEEDS_BACKUP));
        }
        lines(ui, &["Choose a backup marked Stock for Nikon's firmware, or Before write of a version that worked. From a backup with mods, the app can also rebuild Nikon's original. No backup is made now, and no mods are installed."]);
        if !app.snor_mode {
            use_zflashkit(app, ui);
        }
        if !app.write_open {
            lines(ui, &[GO_BACK_FIRST]);
        }
        let mut chosen = None;
        ui.horizontal_wrapped(|ui| {
            ui.add_enabled_ui(!app.sapp_images.is_empty(), |ui| {
                egui::ComboBox::from_id_salt("recovery_session")
                    .selected_text(t("Choose backup EG…"))
                    .width(215.)
                    .show_ui(ui, |ui| {
                        ui.set_max_width(480.);
                        // Nikon's firmware first, then the newest backups.
                        let mut images: Vec<_> = app.sapp_images.iter().collect();
                        images.sort_by_key(|i| {
                            i.expected.as_deref()
                                != Some(zf_repacker_core::constants::STOCK_EG_SHA256)
                        });
                        for image in images {
                            let folder = image
                                .path
                                .parent()
                                .and_then(|p| p.file_name())
                                .unwrap_or_default()
                                .to_string_lossy();
                            let label = if image.path.ends_with("eg-live-before.bin") {
                                t("Before write")
                            } else {
                                t("After write")
                            };
                            let kind = if image.expected.as_deref()
                                == Some(zf_repacker_core::constants::STOCK_EG_SHA256)
                            {
                                t("Stock")
                            } else {
                                t("Custom EG")
                            };
                            // A regular EG that lies in the backup folder has only its own name.
                            let text = if image.capture.is_some() {
                                format!("{kind} · {label} · {folder}")
                            } else {
                                portable_path(&image.path)
                            };
                            if ui
                                .selectable_label(app.sapp_recovery.as_ref() == Some(image), text)
                                .clicked()
                            {
                                chosen = Some(image.path.clone());
                                // A choice by keyboard or VoiceOver is no mouse click, so the list would stay open.
                                ui.memory_mut(|m| m.close_popup());
                            }
                        }
                    });
            });
            if widgets::secondary_button(ui, t("Choose EG / NOR File…"), true).clicked() {
                if let Some(path) = rfd::FileDialog::new()
                    .set_title(t(
                        "Select EG (.eg.bin / .bi) or 128 MiB nor-full-128m.bin for Recovery",
                    ))
                    .add_filter(t("EG / NOR binary"), &["bin", "bi", "eg"])
                    .pick_file()
                {
                    chosen = Some(path);
                }
            }
            if widgets::chip_button(ui, t("Rescan backups"), false).clicked() {
                app.refresh_sapp_backup_status();
            }
            open_backup_folder(app, ui);
        });
        if let Some(path) = chosen {
            app.pick_eg(&path);
        }
        pick_result(app, ui);
        if let Some(source) = app.sapp_recovery.clone() {
            quiet(ui, &portable_path(&source.path));
            if source.path.is_file() {
                sha_of(app, ui, &source.path);
            } else {
                note(
                    ui,
                    theme::verify_fail(),
                    t("Selected recovery EG / NOR file was not found."),
                );
            }
            if app.recovery_modded {
                let original = source.capture.is_none()
                    && source.expected.as_deref()
                        == Some(zf_repacker_core::constants::STOCK_EG_SHA256);
                ui.label(t("This file holds mods. What should go back?"));
                ui.horizontal_wrapped(|ui| {
                    for (choice, label) in [
                        (false, "This version, with its mods"),
                        (true, "Nikon's original, rebuilt from it"),
                    ] {
                        let allowed = choice || app.recovery_record.is_some() && !app.recovery_erased;
                        ui.add_enabled_ui(allowed, |ui| {
                            if widgets::chip_button(ui, t(label), original == choice).clicked()
                                && original != choice
                            {
                                app.recover_original(choice);
                            }
                        });
                    }
                });
                if app.recovery_record.is_none() {
                    quiet(ui, t("No backup record shows that this file was read from a camera. Recovery installs no mods, so only Nikon's original can go back."));
                } else if app.recovery_erased {
                    quiet(ui, t(crate::sapp_guard::ERASED_CRC));
                }
            }
        } else {
            quiet(ui, t("Choose eg-live-before.bin or nor-full-128m.bin from a backup, or a stock EG. The snor-user and nor-bootloader files are only parts of a backup."));
        }
    });
}

/// The second file of the advanced recovery.
fn snor_source(app: &mut RepackerApp, ui: &mut Ui) {
    card(ui, t("Which settings and calibration should go back?"), |ui| {
        note(ui, theme::verify_fail(), t("Only use a backup of this exact camera. The app also compares the file with the camera and refuses one that looks like another camera."));
        let mut chosen = None;
        ui.horizontal_wrapped(|ui| {
            // Usually both files come from one backup.
            let beside = app
                .sapp_recovery
                .as_ref()
                .map(|s| s.path.with_file_name("snor-user-0x05980000.bin"))
                .filter(|p| p.is_file());
            if let Some(path) = beside {
                if app.backup_age(&path) == BackupAge::After {
                    // Once is enough, if the file was chosen by hand as well.
                    if app.snor_pick.is_none() {
                        note(ui, theme::verify_fail(), t(HALF_SETTINGS));
                    }
                } else if widgets::secondary_button(ui, t("Use SNOR from the same backup"), true).clicked() {
                    chosen = Some(path);
                }
            }
            if widgets::secondary_button(ui, t("Choose SNOR / NOR File…"), true).clicked() {
                if let Some(path) = rfd::FileDialog::new()
                    .set_title(t("Choose snor-user-0x05980000.bin or nor-full-128m.bin"))
                    .add_filter("SNOR / NOR", &["bin"])
                    .pick_file()
                {
                    chosen = Some(path);
                }
            }
        });
        if let Some(path) = chosen {
            app.pick_snor(&path);
        }
        if let Some((ok, text)) = &app.snor_pick {
            let color = if *ok { theme::verify_pass() } else { theme::verify_fail() };
            note(ui, color, text);
        }
        match app.sapp_snor.clone() {
            Some(source) => {
                quiet(ui, &portable_path(&source.path));
                sha_of(app, ui, &source.path);
            }
            None => quiet(ui, t("Choose snor-user-0x05980000.bin or nor-full-128m.bin from a backup of this camera.")),
        }
    });
}

/// Asked before the advanced recovery opens. The normal one never shows SNOR.
pub fn snor_caution(app: &mut RepackerApp, ctx: &egui::Context) {
    let Some(mut sure) = app.snor_caution else {
        return;
    };
    let (mut go, mut normal, mut back) = (false, false, false);
    let first = if app.settings_open.is_some() {
        SETTINGS_OPEN
    } else {
        "Try the normal recovery first. It only restores the firmware (EG), and that is enough in most cases."
    };
    let modal = widgets::dialog(ctx, egui::Id::new("snor_caution"), 600., |ui| {
        ui.label(
            RichText::new(t("Caution: this also replaces settings and calibration"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        widgets::red_box(
            ui,
            &[
                t("SNOR holds the settings and the factory calibration of one single camera. Data from another camera, or a damaged file, can potentially brick it.").into(),
                t(first).into(),
            ],
        );
        lines(ui, &["You need a backup of this exact camera that was made while it was working."]);
        if app.settings_open.is_some() {
            lines(ui, &["Normal recovery (EG) is only for people without a settings file. The settings then stay half-written."]);
        }
        widgets::checkbox(ui, &mut sure, RichText::new(t("My backup is from this exact camera.")), true);
        ui.horizontal_wrapped(|ui| {
            back = widgets::outline_cta(ui, t("Go back"), true).clicked();
            normal = widgets::outline_cta(ui, t("Normal recovery (EG)"), true).clicked();
            go = widgets::primary_shutter_cta(ui, t("Continue"), sure).clicked();
        });
    });
    app.snor_caution = Some(sure);
    if go || normal {
        app.snor_caution = None;
        app.unfinished_write = false;
        app.enter_recovery(go);
    } else if back || modal.should_close() {
        app.snor_caution = None;
    }
}

/// Asked for each settings file whose date does not settle when it was made.
pub fn snor_unclear(app: &mut RepackerApp, ctx: &egui::Context) {
    let Some((source, mut sure)) = app.snor_unclear.clone() else {
        return;
    };
    let (mut go, mut back) = (false, false);
    let modal = widgets::dialog(ctx, egui::Id::new("snor_unclear"), 600., |ui| {
        ui.label(
            RichText::new(t("The date of this backup is unclear"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        widgets::red_box(ui, &[t(UNCLEAR_SETTINGS).into()]);
        quiet(ui, &portable_path(&source.path));
        widgets::checkbox(ui, &mut sure, RichText::new(t("I want to use this file anyway.")), true);
        ui.horizontal_wrapped(|ui| {
            back = widgets::outline_cta(ui, t("Go back"), true).clicked();
            go = widgets::primary_shutter_cta(ui, t("Use this file"), sure).clicked();
        });
    });
    app.snor_unclear = Some((source, sure));
    if go {
        app.confirm_unclear_snor();
    } else if back || modal.should_close() {
        app.snor_unclear = None;
        app.snor_pick = None;
    }
}

const STAY_IN_SAPP: &str = "Do not start the camera normally. Leave it in SAPP and connected.";

/// When it is safe to pull the plug.
pub(crate) const FAULT: &str = "One long blink followed by many short ones, again and again, is a confirmed fault: SAPP has stopped. Now it is safe to unplug USB, take the battery out for 10 seconds and start SAPP again.";

/// The helper's own words, see rev43_usb.py.
pub(crate) const DIFFERENCE: &str = "The final check found a difference. Do not start the camera normally. Leave it switched on in SAPP and read it again once. If it still differs, use Recovery.";
pub(crate) const OTHER_AREA: &str = "The final check found a difference outside the firmware. Do not start the camera normally. Leave it switched on in SAPP and use Recovery.";
pub(crate) const BAD_SETTINGS: &str = "The final check found a difference, and the settings may be wrong too. Do not start the camera normally. Leave it switched on in SAPP and use the advanced recovery with both files. If another camera is connected now, connect the first one again.";
pub(crate) const BOOT_CHANGED: &str = "The bootloader has changed. Do not switch the camera off, do not take the battery out and do not unplug USB. Without its bootloader the camera may never start again, not even in SAPP.";

const BOOT_GUIDE: &str = "This app cannot write the bootloader. The guide SAPP: lamp codes and errors explains what to do now.";

/// The whole page while the bootloader alarm is set. No other text may say anything else.
pub fn boot_page(ui: &mut Ui) {
    widgets::red_box(ui, &[t(BOOT_CHANGED).into()]);
    lines(ui, &[BOOT_GUIDE]);
}

/// The only way out of the alarm.
pub fn boot_dock(app: &mut RepackerApp, ui: &mut Ui) {
    let label = RichText::new(t("The bootloader was repaired and checked, or this is another camera."));
    widgets::checkbox(ui, &mut app.boot_sure, label, true);
    if widgets::outline_cta(ui, t("Continue"), app.boot_sure).clicked() {
        app.clear_boot_alarm();
    }
}

/// The write that stopped included settings.
const SETTINGS_OPEN: &str = "The settings may be half-written too, so choose both files again: the firmware and the settings.";

/// An older app did not note whether settings were written.
fn settings_hint(app: &RepackerApp, ui: &mut Ui) {
    if app.settings_open.is_some() {
        note(ui, theme::verify_fail(), t(SETTINGS_OPEN));
    }
    if app.older_note.is_some() {
        note(ui, theme::verify_fail(), t("If you used the advanced recovery, choose both files again: the firmware and the settings."));
    }
}

/// The firmware is confirmed, but settings of an earlier write are not.
const SETTINGS_LEFT: &str = "The firmware is complete, but the settings of the camera whose write stopped may still be half-written. To restore both, connect that camera, not another one, and choose Start recovery.";

/// Recovery confirmed its own files, but no area that it does not write.
const OUTSIDE_LEFT: &str = "An earlier check found a difference in an area outside the firmware. This area was not repaired and may still differ.";

/// After a force quit, a crash or a failed write.
pub fn unfinished(app: &mut RepackerApp, ctx: &egui::Context) {
    if app.boot_alarm {
        let mut close = false;
        widgets::dialog(ctx, egui::Id::new("unfinished_write"), 620., |ui| {
            ui.label(
                RichText::new(t("The last write was not confirmed"))
                    .font(theme::font_display())
                    .color(theme::engrave()),
            );
            boot_page(ui);
            close = widgets::outline_cta(ui, t("Close"), true).clicked();
        });
        if close {
            app.unfinished_write = false;
            app.set_tab(crate::app::ActiveTab::SappFlash);
        }
        return;
    }
    let (mut recover, mut fine) = (false, false);
    widgets::dialog(ctx, egui::Id::new("unfinished_write"), 620., |ui| {
        ui.label(
            RichText::new(t("The last write was not confirmed"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        widgets::red_box(
            ui,
            &[
                t("The app was closed during a write, or the write stopped. The camera may hold a half-written firmware.").into(),
                t("Do not unplug the cable and do not switch the camera off.").into(),
            ],
        );
        lines(
            ui,
            &[
                "The write may still be running in the background. Wait while the green lamp blinks 5 times and pauses.",
                "When it blinks 2 or 3 times and pauses, the camera is idle. Leave it on, open Recovery and write a saved firmware back.",
                FAULT,
            ],
        );
        settings_hint(app, ui);
        ui.horizontal_wrapped(|ui| {
            recover = widgets::primary_shutter_cta(ui, t("Open Recovery"), true).clicked();
            fine = widgets::outline_cta(ui, t("The camera already works"), true).clicked();
        });
    });
    if recover {
        // The note stays until a write was confirmed.
        app.resume_recovery();
    } else if fine {
        app.forget_unfinished_write();
    }
}

pub fn render(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    if let Some(error) = &app.sapp_bundle_error {
        ui.colored_label(theme::verify_fail(), error);
    }
    let busy = app.is_sapp_running() || app.running_build().is_some() || app.card_format.is_some();
    let live = |job: &&SappBackgroundJob| job.running && job.kind.moves_data();
    if app.sapp_job.as_ref().filter(live).is_some() {
        ui.add_enabled_ui(false, |ui| overview(app, ui));
        if let Some(job) = &app.sapp_job {
            live_log(ui, job);
        }
        return;
    }
    ui.add_enabled_ui(!busy, |ui| {
        overview(app, ui);
        if app.sapp_recovery_mode && app.usb_step != UsbStep::Write {
            card(ui, t("Before you start"), |ui| {
                let text = if app.snor_mode {
                    "You need a backup of this exact camera that was made while it was working."
                } else {
                    NEEDS_BACKUP
                };
                note(ui, theme::verify_fail(), t(text));
            });
        }
        match app.usb_step {
            UsbStep::Card => card_step(app, ui),
            UsbStep::Connect => connect_step(app, ui),
            UsbStep::Backup => backup_step(app, ui),
            UsbStep::Verify => verify_step(app, ui),
            UsbStep::Write => write_step(app, ui),
        }
    });
    if let Some(job) = &app.sapp_job {
        details(ctx, ui, job);
    }
}

fn details(ctx: &egui::Context, ui: &mut Ui, job: &SappBackgroundJob) {
    let failed = job.last_success == Some(false);
    widgets::flat_panel(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.horizontal_wrapped(|ui| {
            ui.label(RichText::new(t(&job.label)).font(theme::font_body_sm()));
            if job.round1_passed {
                widgets::status_pill(ui, t("Backup verified"), StatusTone::Pass);
            }
            if job.round2_passed {
                widgets::status_pill(ui, t("Readback verified"), StatusTone::Pass);
            }
            if let Some(dir) = job.session_backup_dir.as_ref().filter(|p| p.is_dir()) {
                if widgets::chip_button(ui, t("Open Session Backup"), false).clicked() {
                    crate::platform::reveal(dir);
                }
            }
            if widgets::chip_button(ui, t("Copy Log"), false).clicked() {
                shared::copy_text(ctx, &job.log_lines.join("\n"));
            }
        });
        if let Some(status) = job.capture_status {
            quiet(ui, &format!("{} · {}", t("Camera backup"), t(status)));
        }
        egui::CollapsingHeader::new(t("Transfer log"))
            .default_open(failed || job.kind.moves_data())
            .show(ui, |ui| log_window(ui, job, 320.));
    });
}

fn log_window(ui: &mut Ui, job: &SappBackgroundJob, height: f32) {
    Frame::new()
        .fill(theme::body())
        .stroke(Stroke::new(1_f32, theme::hair()))
        .inner_margin(Margin::same(8))
        .show(ui, |ui| {
            egui::ScrollArea::vertical()
                .id_salt("transfer_log")
                .min_scrolled_height(height)
                .max_height(height)
                .auto_shrink([false, false])
                .stick_to_bottom(true)
                .show(ui, |ui| {
                    ui.spacing_mut().item_spacing.y = 2.;
                    for line in &job.log_lines {
                        let color = if line.contains("ERROR") || line.contains("FAILED") {
                            theme::verify_fail()
                        } else {
                            theme::text()
                        };
                        ui.add(
                            egui::Label::new(
                                RichText::new(line).font(theme::font_mono_sm()).color(color),
                            )
                            .wrap(),
                        );
                    }
                });
        });
}

/// While the app reads or writes, the page is the live log. The progress bar is
/// in the dock below it.
fn live_log(ui: &mut Ui, job: &SappBackgroundJob) {
    card(ui, t(&job.label), |ui| {
        if !job.kind.is_full_flash() {
            quiet(ui, t("The app only reads from the camera now. Nothing is written."));
        }
        ui.label(RichText::new(t("Transfer log")).font(theme::font_body_sm()));
        let room = ui.clip_rect().bottom() - ui.cursor().top() - 48.;
        // On a small screen two lines are left. The newest one must not lie below the page.
        log_window(ui, job, room.clamp(32., 520.));
    });
}

pub fn transfer(ui: &mut Ui, job: &SappBackgroundJob, wide: bool) {
    if job.running && job.kind.is_full_flash() {
        Frame::new()
            .fill(theme::WRITE_BANNER)
            .inner_margin(Margin::same(8))
            .show(ui, |ui| {
                ui.set_width(ui.available_width());
                ui.strong(
                    RichText::new(t("DO NOT UNPLUG USB OR POWER OFF CAMERA"))
                        .color(egui::Color32::WHITE),
                );
            });
    }
    if wide && !job.kind.is_full_flash() {
        ui.horizontal_wrapped(|ui| {
            for (i, name) in [
                t("Connect"),
                t("Back up"),
                t("Check without writing"),
                t("Write"),
                t("Verify"),
                t("Done"),
            ]
            .iter()
            .enumerate()
            {
                let relevant = match job.kind {
                    SappJobKind::Probe | SappJobKind::StageSappLed => i == 0 || i == 5,
                    SappJobKind::BackupOnly => i <= 1 || i == 5,
                    SappJobKind::VerifyBackup => matches!(i, 0 | 4 | 5),
                    SappJobKind::PreflightFlash => matches!(i, 0 | 2 | 5),
                    SappJobKind::RecoverEg => i != 2,
                    SappJobKind::ApplyFlash => true,
                };
                if !relevant {
                    continue;
                }
                if i > 0 {
                    ui.weak("›");
                }
                let active = job.phase_index as usize == i;
                let emphasis = crate::motion::switch(
                    ui.ctx(),
                    ui.id().with(("phase", i)),
                    active,
                    crate::motion::SELECT,
                );
                let label = if i == 0 && job.kind == SappJobKind::StageSappLed {
                    t("Stage SD")
                } else {
                    *name
                };
                ui.label(RichText::new(label).font(theme::font_body_sm()).color(
                    theme::lerp_color(theme::graphite(), theme::engrave(), emphasis),
                ));
            }
        });
    }
    let secs = job.elapsed_secs() as u64;
    if wide && job.kind.is_full_flash() {
        for (idx, stage) in job.stages.iter().enumerate() {
            let stage_failed = job.last_success == Some(false) && stage.active;
            let stage_running = job.running && stage.active && !stage.skipped && !stage.done;
            ui.horizontal_wrapped(|ui| {
                ui.label(
                    RichText::new(t(stage.title))
                        .font(theme::font_body_sm())
                        .strong()
                        .color(if stage_failed {
                            theme::verify_fail()
                        } else if stage.active || stage.done {
                            theme::engrave()
                        } else {
                            theme::graphite()
                        }),
                );
                let pct_text = if stage.skipped {
                    t("Skipped").to_string()
                } else {
                    stage.percentage().unwrap_or_else(|| "—".into())
                };
                ui.monospace(pct_text);
                if !stage.active || stage.detail != job.phase_detail {
                    ui.label(
                        RichText::new(t(&stage.detail))
                            .font(theme::font_mono_sm())
                            .color(if stage.skipped {
                                theme::verify_warn()
                            } else {
                                theme::graphite()
                            }),
                    );
                }
            });
            widgets::stage_progress_bar(
                ui,
                ("stage", job.started_at, idx),
                stage.progress,
                stage_running,
                stage.measured,
                stage_failed,
                (idx == 1 && !stage.done) || (idx == 2 && !job.round2_passed),
            );
            if idx < 2 {
                ui.add_space(3.);
            }
        }
        ui.horizontal_wrapped(|ui| {
            ui.monospace(format!("{:02}:{:02}", secs / 60, secs % 60));
            ui.label(RichText::new(t(&job.phase_title)).strong().color(
                if job.unconfirmed() || job.last_success == Some(false) {
                    theme::verify_fail()
                } else {
                    theme::engrave()
                },
            ));
            ui.label(RichText::new(t(&job.phase_detail)).font(theme::font_mono_sm()));
        });
    } else {
        widgets::transfer_bar(ui, job);
        ui.horizontal_wrapped(|ui| {
            ui.monospace(format!("{:02}:{:02}", secs / 60, secs % 60));
            if let Some(pct) = job.active_percentage() {
                ui.monospace(pct);
            }
            ui.label(RichText::new(t(&job.phase_title)).strong().color(
                if job.unconfirmed() || job.last_success == Some(false) {
                    theme::verify_fail()
                } else {
                    theme::engrave()
                },
            ));
        });
        ui.label(RichText::new(t(&job.phase_detail)).font(theme::font_mono_sm()));
    }
}

/// One sentence on what comes next, one main action on the right.
pub fn dock(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    if let Some(job) = app.sapp_job.as_ref().filter(|j| j.running) {
        transfer(ui, job, true);
        return;
    }
    let missing_win_cli = cfg!(windows)
        && app
            .sapp_bundle
            .as_ref()
            .is_some_and(|b| !b.sapp_cli_path.is_file());
    let blocked = if app.sapp_bundle.is_none() {
        Some("USB SAPP tools missing from app bundle.")
    } else if app.running_build().is_some() {
        Some("Wait for the SD build to finish.")
    } else if missing_win_cli {
        Some("Windows USB requires sapp.exe in the sapp folder.")
    } else {
        None
    };
    if let Some(reason) = blocked {
        note(ui, theme::verify_fail(), t(reason));
        return;
    }
    // The reason for a failure stays next to the button that repeats the step.
    if let Some(job) = app.sapp_job.as_ref().filter(|j| j.last_success == Some(false) && !app.refusal_is_old()) {
        let first = job.error.lines().next().unwrap_or_default();
        let text = match job.rejection {
            Some(reason) => t(reason),
            // The first line says what to do, the rest is for the log.
            None if first.is_empty() || known(first) => t(first),
            None => t("The step stopped with an unexpected message. Look at the green lamp first. With 5 blinks, wait and touch neither the battery nor the cable; if the cable is already out, plug it back in. With 2 or 3 blinks, leave the camera on, check the cable and check the connection again."),
        };
        if !text.is_empty() {
            egui::ScrollArea::vertical()
                .id_salt("dock_error")
                .max_height(70.)
                .show(ui, |ui| {
                    note(ui, theme::verify_fail(), text);
                    if job.rejection.is_none() && !known(first) {
                        quiet(ui, first);
                    }
                    if job.kind.is_full_flash() && job.nothing_written() {
                        ui.label(t(crate::sapp_runner::NOTHING_WRITTEN));
                    }
                });
        }
    }
    match app.usb_step {
        UsbStep::Card => card_dock(app, ui),
        UsbStep::Connect => connect_dock(app, ctx, ui),
        UsbStep::Backup => backup_dock(app, ctx, ui),
        UsbStep::Verify => verify_dock(app, ctx, ui),
        UsbStep::Write => write_dock(app, ctx, ui),
    }
}

/// Buttons stay in the order of the work. Only the next useful one is solid.
fn cta(ui: &mut Ui, label: &str, enabled: bool, next: bool) -> bool {
    if next {
        widgets::primary_shutter_cta(ui, label, enabled)
    } else {
        widgets::outline_cta(ui, label, enabled)
    }
    .clicked()
}

fn card_dock(app: &mut RepackerApp, ui: &mut Ui) {
    let selected = app.selected_sd_volume().cloned();
    let checked = app.sapp_card.as_ref().filter(|_| selected.is_some());
    let suitable = checked.is_some_and(|(_, c)| c.problems.is_empty());
    let fresh = checked.is_some_and(|(_, c)| c.problems.is_empty() && !c.has_photos);
    ui.label(t(match (&selected, fresh) {
        (None, _) => "Choose your SD card above, or continue if you already have a SAPP card.",
        (Some(_), false) => "Format the card in this app or on the computer, not in the camera. Copy your photos to the computer first.",
        (Some(_), true) => "The card is ready. Copy SAPPLED.BIN to it.",
    }));
    let ready = selected.is_some() && app.card_format.is_none();
    let (mut format, mut copy) = (false, false);
    ui.horizontal_wrapped(|ui| {
        format = cta(ui, t("Format card…"), ready, ready && !fresh);
        copy = cta(ui, t("Copy SAPPLED.BIN…"), ready && suitable && app.can_stage(), ready && fresh);
        if cta(ui, t("I have a SAPP card"), true, false) {
            app.usb_step = UsbStep::Connect;
        }
    });
    let Some(vol) = selected else {
        return;
    };
    if format {
        app.open_review(Review::Format(vol.path, CardFormat::Sapp));
    } else if copy {
        app.open_stage_review(vol.path);
    }
}

fn connect_dock(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    let port = app.selected_tty().map(str::to_owned);
    let probed = app.probed();
    let several = port.is_none() && app.sapp_detected_ports.len() > 1;
    ui.label(match &port {
        Some(port) => fill("Camera port found: {}", &[port]),
        None if several => t("More than one USB port found. Unplug the other devices, or click the camera:").into(),
        None => t("Waiting for the camera. The green lamp must blink before you connect USB-C.").into(),
    });
    if several {
        ui.horizontal_wrapped(|ui| {
            for port in app.sapp_detected_ports.clone() {
                if widgets::chip_button(ui, &port, false).clicked() {
                    app.sapp_tty_override = port;
                    app.reset_probe();
                }
            }
        });
    }
    ui.horizontal_wrapped(|ui| {
        if cta(ui, t("Back"), true, false) {
            app.usb_step = UsbStep::Card;
        }
        if port.is_none() {
            if cta(ui, t("Refresh USB SAPP Ports"), true, false) {
                app.refresh_sapp_usb_ports();
            }
        } else if cta(ui, t("Check connection"), true, !probed) {
            app.start_sapp_probe(ctx);
        }
        let next = if app.sapp_recovery_mode {
            "Next · Recovery"
        } else {
            "Next · Back up"
        };
        if cta(ui, t(next), probed, probed) {
            app.usb_step = if app.sapp_recovery_mode {
                UsbStep::Write
            } else {
                UsbStep::Backup
            };
        }
    });
}

fn backup_dock(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    if !app.probed() {
        reconnect(app, ui);
        return;
    }
    if !app.camera_works {
        ui.label(t("Choose one."));
        ui.horizontal_wrapped(|ui| {
            if cta(ui, t("THE CAMERA IS FULLY WORKING"), true, true) {
                app.camera_works = true;
            }
            if cta(ui, t("It is not working · Recovery"), true, false) {
                app.resume_recovery();
            }
        });
        return;
    }
    let ready = app.sapp_backup.is_some();
    ui.label(t(if ready {
        "The backup is saved. Now it must be compared with the camera."
    } else {
        "Keep the camera connected. This only reads from the camera."
    }));
    ui.horizontal_wrapped(|ui| {
        if cta(ui, t("Back"), true, false) {
            app.camera_works = false;
        }
        let label = t(if ready { "Back up again" } else { "Back up now" });
        if cta(ui, label, app.backup_folder_valid(), !ready) {
            app.start_sapp_backup(ctx);
        }
        if cta(ui, t("Next · Verify backup"), ready, ready) {
            app.usb_step = UsbStep::Verify;
        }
    });
}

fn verify_dock(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    if !app.probed() {
        reconnect(app, ui);
        return;
    }
    let verified = app.sapp_verified;
    ui.label(t(if verified {
        "The backup is identical to the camera. Build / Flash is now open in the top bar."
    } else {
        "The backup is not confirmed yet. Build / Flash stays hidden."
    }));
    ui.horizontal_wrapped(|ui| {
        if cta(ui, t("Back up again"), true, false) {
            app.usb_step = UsbStep::Backup;
            app.start_sapp_backup(ctx);
        }
        if cta(ui, t("Compare with the camera"), true, !verified) {
            app.start_sapp_verify(ctx);
        }
        if verified && cta(ui, t("Next · Build / Flash"), true, true) {
            app.usb_step = UsbStep::Write;
        }
    });
}

fn reconnect(app: &mut RepackerApp, ui: &mut Ui) {
    ui.label(t("The connection was closed. Check it again before you continue."));
    if widgets::primary_shutter_cta(ui, t("Connect again"), true).clicked() {
        app.usb_step = UsbStep::Connect;
    }
}

fn write_dock(app: &mut RepackerApp, ctx: &egui::Context, ui: &mut Ui) {
    if app.write_finished() {
        ui.horizontal_wrapped(|ui| {
            if app.settings_open.is_some() && cta(ui, t("Start recovery"), true, true) {
                app.resume_recovery();
            }
            if widgets::outline_cta(ui, t("Start over"), true).clicked() {
                // Check again only borrowed the recovery page.
                if app.sapp_job.take().is_some_and(|j| !j.kind.is_full_flash()) {
                    app.set_recovery_mode(false);
                }
                app.usb_step = UsbStep::Connect;
            }
        });
        return;
    }
    if app.write_failed() {
        ui.horizontal_wrapped(|ui| {
            let again = app.recheck.is_some();
            if again && widgets::primary_shutter_cta(ui, t("Check again"), true).clicked() {
                app.start_recheck();
            }
            let start = if again { widgets::outline_cta } else { widgets::primary_shutter_cta };
            if start(ui, t("Start recovery"), true).clicked() {
                app.resume_recovery();
            }
        });
        return;
    }
    if !app.probed() {
        reconnect(app, ui);
        return;
    }
    let recovery = app.sapp_recovery_mode;
    let checked = app.checked_write().cloned();
    let can_check = app.flash_plan().is_some();
    let settings_left = app.settings_open.is_some() && checked.as_ref().is_some_and(|c| c.units == 0);
    match &checked {
        Some(_) if settings_left => note(ui, theme::verify_fail(), t(SETTINGS_LEFT)),
        Some(c) if c.units == 0 => {
            if app.outside_differs {
                note(ui, theme::verify_warn(), t(OUTSIDE_LEFT));
            } else {
                note(
                    ui,
                    theme::verify_pass(),
                    t("The camera already has exactly this firmware. Nothing needs to be written."),
                );
            }
            ui.label(t("Unplug USB-C, take the battery out and put it back in. Turn the lever to photo and switch the camera on without any buttons. If it does not work with this firmware, choose another backup in Recovery."));
        }
        Some(c) => {
            let total = app.sapp_preflight.as_ref().map_or(0, |p| p.total_units());
            ui.label(fill(
                "Check passed. {} of {} blocks will be written. Nothing is written yet.",
                &[&c.units, &total],
            ));
            if let Some((places, hooks)) = c.build_check {
                quiet(ui, &fill(
                    "Ready to build: {} changed places, the code around them and {} hooks were checked.",
                    &[&places, &hooks],
                ));
            }
        }
        None => {
            ui.label(t(if can_check {
                "First check without writing. The app compares the new firmware with the camera."
            } else if !app.write_unlocked() {
                "Make and verify a backup first."
            } else if !recovery && app.sapp_backup.as_ref().is_some_and(|b| !b.takes_mods()) {
                "The mods need a camera with C 3.01. Update it with Nikon's file, then back up again."
            } else if app.snor_mode {
                "Choose both files: the firmware and the settings."
            } else if recovery {
                "Choose the firmware to restore."
            } else {
                "Choose the starting firmware first."
            }));
        }
    }
    let ready = checked.is_some();
    let changes = checked.is_some_and(|c| c.units > 0);
    ui.horizontal_wrapped(|ui| {
        if cta(ui, t("Back"), true, false) {
            app.usb_step = if recovery {
                UsbStep::Connect
            } else {
                UsbStep::Verify
            };
        }
        let check = t(if ready { "Check again" } else { "Check without writing" });
        if cta(ui, check, can_check, !ready) {
            app.preflight(ctx);
        }
        let write = t(if recovery {
            "Restore to camera…"
        } else {
            "Write to camera…"
        });
        if settings_left && cta(ui, t("Start recovery"), true, true) {
            app.resume_recovery();
        }
        // Zero blocks: there is nothing to write.
        if !app.rechecking() && cta(ui, write, ready && changes, ready && changes) {
            app.open_review(Review::Write);
        }
    });
}

/// Every erase and every write asks twice: first what will happen, with a
/// checkbox, then a last warning with a separate button.
pub fn review(app: &mut RepackerApp, ctx: &egui::Context) {
    let Some(action) = app.sapp_review.clone() else {
        return;
    };
    let last = app.sapp_final;
    if last && app.asks_if_image_works() {
        image_works(app, ctx);
        return;
    }
    let (mut go, mut back, mut cancel) = (false, false, false);
    let modal = widgets::dialog(ctx, egui::Id::new(("sapp_review", last)), 520., |ui| {
        ui.label(
            RichText::new(review_title(app, &action, last))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        if last {
            last_warning(app, ui, &action);
        } else if matches!(action, Review::Format(..)) {
            widgets::amber_box(
                ui,
                &[t("Formatting deletes every photo and video on this card. The camera itself is not changed.").into()],
            );
        } else {
            widgets::disclaimer_banner(ui);
        }
        let valid = last_or_details(app, ui, &action, last);
        if !last {
            let label = match action {
                Review::Format(..) => "I have copied everything I want to keep from this card.",
                Review::Stage(_) => "The drive is correct. The card is freshly formatted, or its files are backed up.",
                Review::Write => "I checked this. The battery is full and I accept the risk.",
            };
            widgets::checkbox(ui, &mut app.sapp_confirmed, RichText::new(t(label)), valid);
        }
        ui.add_space(4.);
        ui.horizontal_wrapped(|ui| {
            if last {
                back = widgets::outline_cta(ui, t("Go back"), true).clicked();
            } else {
                cancel = widgets::outline_cta(ui, t("Cancel"), true).clicked();
            }
            let label = t(match (&action, last) {
                (_, false) => "Continue",
                (Review::Format(_, CardFormat::Gpt), true) if cfg!(windows) => "Open Disk Management",
                (Review::Format(..), true) if cfg!(windows) => "Open the Windows format window",
                (Review::Format(..), true) => "Delete and format",
                (Review::Stage(_), true) => "Copy SAPPLED.BIN",
                (Review::Write, true) if app.sapp_recovery_mode => "Restore to camera now",
                (Review::Write, true) => "Write to camera now",
            });
            go = widgets::primary_shutter_cta(ui, label, valid && app.sapp_confirmed).clicked();
        });
    });
    if go && last {
        app.confirm_sapp_review(ctx);
    } else if go {
        app.sapp_final = true;
    } else if back {
        app.open_review(action);
    } else if cancel || modal.should_close() {
        app.close_review();
    }
}

/// Between the two confirmations of a recovery. A checksum cannot answer this question.
fn image_works(app: &mut RepackerApp, ctx: &egui::Context) {
    let (Some(source), Some(checked)) = (app.sapp_recovery.clone(), app.checked_write().cloned()) else {
        app.close_review();
        return;
    };
    let stock = checked.target.expected.as_deref()
        == Some(zf_repacker_core::constants::STOCK_EG_SHA256);
    let after = ["eg-live-after.bin", "nor-postverify-128m.bin"]
        .iter()
        .any(|name| source.path.ends_with(name));
    let (mut go, mut other) = (false, false);
    let modal = widgets::dialog(ctx, egui::Id::new("image_works"), 520., |ui| {
        ui.label(
            RichText::new(t("Does this backup work?"))
                .font(theme::font_display())
                .color(theme::engrave()),
        );
        ui.label(fill("Firmware {} goes back to the camera.", &[&checked.version]));
        quiet(ui, &portable_path(&source.path));
        if let Some(snor) = &app.sapp_snor.as_ref().filter(|_| app.snor_mode) {
            quiet(ui, &portable_path(&snor.path));
        }
        lines(ui, &["Recovery writes exactly what you chose. The app can check that the file is complete, but not that a camera works with it."]);
        if stock {
            done(ui, t("This is Nikon's original C 3.01. Its SHA-256 is correct."));
        } else {
            if after {
                note(ui, theme::verify_fail(), t("This backup was saved right after a write. It proves a correct copy, not that the camera started with it."));
            }
            note(ui, theme::verify_warn(), t("Not sure? Choose a backup marked Stock instead."));
        }
        if app.snor_mode {
            note(ui, theme::verify_fail(), t("Both files must be from this exact camera."));
        }
        widgets::checkbox(
            ui,
            &mut app.image_works.0,
            RichText::new(t("I am sure: this is the right backup, and the camera worked normally with it.")),
            true,
        );
        ui.add_space(4.);
        ui.horizontal_wrapped(|ui| {
            other = widgets::outline_cta(ui, t("Choose another backup"), true).clicked();
            go = widgets::primary_shutter_cta(ui, t("Yes, it works"), app.image_works.0).clicked();
        });
    });
    if go {
        app.image_works.1 = true;
    } else if other || modal.should_close() {
        app.close_review();
    }
}

fn review_title(app: &RepackerApp, action: &Review, last: bool) -> &'static str {
    t(match action {
        Review::Format(..) if last => "Delete everything on this card?",
        _ if last => "Last warning",
        Review::Format(_, CardFormat::Gpt) => "Format this card with GPT?",
        Review::Format(..) => "Format this card?",
        Review::Stage(_) => "Copy SAPP to this card?",
        Review::Write if app.sapp_recovery_mode => "Check before restoring",
        Review::Write => "Check before writing",
    })
}

fn last_warning(app: &RepackerApp, ui: &mut Ui, action: &Review) {
    let name = app
        .selected_sd_volume()
        .map(|v| format!("{} · {}", v.name, v.capacity_display))
        .unwrap_or_default();
    let texts: Vec<String> = match action {
        Review::Format(..) => {
            widgets::amber_box(
                ui,
                &[
                    fill("All photos, videos and files on {} will be deleted.", &[&name]),
                    t("You cannot get them back. Is everything copied to the computer?").into(),
                ],
            );
            return;
        }
        Review::Stage(_) => vec![
            fill("SAPPLED.BIN will be copied to {}.", &[&name]),
            t("A camera started with this card runs a service program that can change its firmware. A mistake can potentially brick the camera.").into(),
        ],
        Review::Write if app.snor_mode => vec![
            t("This changes the camera's firmware and replaces its settings and calibration. It can potentially brick the camera. The author is not responsible for anything that happens.").into(),
            t("Both files must be from this exact camera.").into(),
            t("Do not unplug the cable, switch the camera off, close this app or let the computer sleep until the app says it is done.").into(),
        ],
        Review::Write => vec![
            t("This changes the camera's firmware. It can potentially brick the camera. The author is not responsible for anything that happens.").into(),
            t("Do not unplug the cable, switch the camera off, close this app or let the computer sleep until the app says it is done.").into(),
        ]
        .into_iter()
        .chain((!app.unknown_models().is_empty() && !app.sapp_recovery_mode).then(|| {
            fill(
                if app.keep_unknown_models {
                    "The AF model {} is not from zf-mods. It stays in the camera as it is."
                } else {
                    "The AF model {} is not from zf-mods. It will be overwritten."
                },
                &[&app.unknown_models().join(", ")],
            )
        }))
        .collect(),
    };
    widgets::red_box(ui, &texts);
}

/// Show the card check. Returns false if the camera cannot start from this card.
fn card_check(ui: &mut Ui, card: &BootCard) -> bool {
    let mut say = |color, text: String| {
        ui.add(egui::Label::new(RichText::new(text).color(color)).wrap());
    };
    for problem in &card.problems {
        let text = match problem {
            CardProblem::Unreadable => t("The computer cannot read this card. Format it to use it.").into(),
            CardProblem::ReadOnly => t("This drive is read-only. Slide the lock switch on the card up, then choose Refresh Drives.").into(),
            CardProblem::Gpt => t("This card has a GPT partition table. The camera cannot start SAPP from it. Format the card in this app, or on the computer as exFAT with Master Boot Record.").into(),
            CardProblem::NoPartitionTable => t("This card has no partition table. Format the card in this app, or on the computer as exFAT with Master Boot Record.").into(),
            CardProblem::NotFirstPartition => t("This is not the first partition on the card. Format the card in this app, or on the computer as exFAT with Master Boot Record.").into(),
            CardProblem::FileSystem(name) => fill("The camera cannot start SAPP from the file system {}. Format the card in this app, or on the computer as exFAT with Master Boot Record.", &[name]),
            CardProblem::OtherSapp(name) => fill("Another SAPP file is on this card: {}. The camera could start that one. Format the card in this app, or on the computer as exFAT with Master Boot Record, or remove the file.", &[name]),
        };
        say(theme::verify_fail(), text);
    }
    if card.problems.is_empty() {
        if card.layout_unknown {
            say(theme::verify_warn(), t("The card format could not be read. Format the card in this app, or on the computer as exFAT with Master Boot Record to be sure.").into());
        } else {
            say(theme::verify_pass(), t("The card format is suitable for SAPP.").into());
        }
    }
    if card.has_photos {
        say(theme::verify_warn(), t("This card still holds photos or videos. Back them up, then format the card in this app, or on the computer as exFAT with Master Boot Record.").into());
    }
    card.problems.is_empty()
}

fn last_or_details(app: &RepackerApp, ui: &mut Ui, action: &Review, last: bool) -> bool {
    match action {
        Review::Format(path, format) => {
            let gpt = *format == CardFormat::Gpt;
            let Some(vol) = app.selected_sd_volume().filter(|v| v.path == *path) else {
                note(ui, theme::verify_fail(), t("Check the selected SD destination."));
                return false;
            };
            if last {
                return true;
            }
            ui.label(
                RichText::new(format!("{} · {}", vol.name, vol.capacity_display))
                    .font(theme::font_title()),
            );
            lines(
                ui,
                &[if gpt {
                    "This gives the card a GPT partition table and exFAT. SAPP does not work from it."
                } else {
                    "Do not format the card in the camera for this step. The app may then not see it correctly, and no file can be copied to it."
                }],
            );
            if app.sapp_card.as_ref().is_some_and(|(_, c)| c.has_photos) {
                note(ui, theme::verify_fail(), t("This card still holds photos or videos."));
            }
            if crate::platform::can_format(vol.drive_type) && !vol.drive_type.is_sd_card() {
                note(ui, theme::verify_fail(), t("The computer does not report this drive as an SD card. Make sure that it is your card in a USB reader, and not a USB stick with your files."));
            }
            if cfg!(windows) && vol.drive_type == zf_repacker_core::sd::DriveKind::Other {
                note(ui, theme::verify_fail(), t("Windows reports this as a built-in drive, not as a memory card. The app does not format it."));
                false
            } else if cfg!(windows) && gpt {
                lines(ui, &["This opens Disk Management. Delete the volumes of the card there, right-click the card, choose Convert to GPT Disk, then create a new volume with exFAT. Windows may refuse this for a card in a card reader.", "If this fails, read how Disk Management in Windows works, then finish the formatting there."]);
                true
            } else if cfg!(windows) {
                lines(ui, &["This opens the Windows format window. Choose exFAT. This does not change a GPT partition table. Change such a card to Master Boot Record (MBR) in Disk Management first.", "If this fails, read how Disk Management in Windows works, then finish the formatting there."]);
                true
            } else if crate::platform::can_format(vol.drive_type) {
                lines(ui, &[if gpt {
                    "The app formats it here and then checks the result."
                } else {
                    "The app formats it here: FAT32 with Master Boot Record (MBR). It then checks the result."
                }, "If this fails, read how to erase a card in Disk Utility, then finish the formatting there."]);
                true
            } else {
                note(ui, theme::verify_warn(), t(if gpt {
                    "The computer reports this as a fixed drive, not as a memory card. The app does not format it. If it is your card, format it in Disk Utility as ExFAT with GUID Partition Map."
                } else {
                    "The computer reports this as a fixed drive, not as a memory card. The app does not format it. If it is your card, format it in Disk Utility as ExFAT with Master Boot Record."
                }));
                if widgets::chip_button(ui, t("Open Disk Utility"), false).clicked() {
                    crate::platform::open_format_tool(path, *format);
                }
                false
            }
        }
        Review::Stage(path) => {
            let valid = app.can_stage()
                && app.selected_sd_volume().is_some_and(|v| v.path == *path)
                && RepackerApp::can_copy_helper(path);
            if last {
                return valid;
            }
            lines(ui, &["Use an empty card that was formatted in this app, or on the computer as exFAT with Master Boot Record."]);
            quiet(ui, t("This copies SAPPLED.BIN to the selected drive and replaces any existing copy. The app never deletes photos."));
            quiet(ui, &portable_path(&path.join("SAPPLED.BIN")));
            let suitable = app
                .sapp_card
                .as_ref()
                .is_none_or(|(_, card)| card_check(ui, card));
            if !valid {
                note(ui, theme::verify_fail(), t("Check the selected SD destination."));
            }
            valid && suitable
        }
        Review::Write => {
            let recovery = app.sapp_recovery_mode;
            if let (Some(plan), Some(checked)) = (&app.sapp_preflight, app.checked_write()) {
                if last {
                    return true;
                }
                ui.label(RichText::new(if recovery {
                    fill("Firmware {} goes back to the camera.", &[&checked.version])
                } else {
                    fill("Your mods go to the camera as version {}.", &[&checked.version])
                }));
                ui.label(fill("{} of {} blocks will be written.", &[&checked.units, &plan.total_units()]));
                if let Some(n) = checked.snor_units {
                    note(ui, theme::verify_fail(), &fill("{} of them are settings and calibration (SNOR).", &[&n]));
                }
                quiet(ui, t("The bootloader is never written."));
                if plan.backup.is_none() {
                    note(ui, theme::verify_warn(), t("No backup of the current state is made."));
                }
                widgets::disclosure(ui, "write_details", t("Details"), |ui| {
                    egui::ScrollArea::vertical()
                        .max_height(150.)
                        .show(ui, |ui| {
                            quiet(ui, &plan.tty);
                            if let Some(dir) = &plan.backup {
                                quiet(ui, &format!("{} · {}", t("Backup folder"), portable_path(dir)));
                            }
                            if let Some((_, banks, af, wifi)) = &plan.build {
                                quiet(ui, &format!("{} · {}", t("Selected mod banks"), banks.replace(',', ", ")));
                                quiet(ui, &format!("AF · {}", af.replace(',', ", ")));
                                if let Some(region) = wifi {
                                    quiet(ui, &fill("Wi-Fi region {}", &[region]));
                                }
                            }
                            quiet(ui, &portable_path(&checked.target.path));
                            if let Some(hash) = &checked.target.expected {
                                quiet(ui, &format!("SHA-256 {hash}"));
                            }
                            if let Some(snor) = &plan.snor {
                                quiet(ui, &portable_path(&snor.path));
                                quiet(ui, &format!("SNOR SHA-256 {}", snor.sha256));
                            }
                        });
                });
                if checked.trailer != Trailer::Valid {
                    ui.colored_label(
                        theme::verify_warn(),
                        format!(
                            "{} · {}",
                            t(checked.trailer.label()),
                            t("Release payload verified. CRC rebuilt on a copy only.")
                        ),
                    );
                }
                if recovery
                    && checked.target.expected.as_deref()
                        != Some(zf_repacker_core::constants::STOCK_EG_SHA256)
                {
                    ui.colored_label(
                        theme::verify_warn(),
                        t("This is a custom EG. A checksum cannot confirm it will boot."),
                    );
                }
                if checked.units == 0 {
                    ui.colored_label(theme::verify_pass(), t("The camera already has exactly this firmware. Nothing needs to be written."));
                }
                lines(
                    ui,
                    &[
                        "Use a fully charged battery. If the camera loses power now, it may not start until you repeat the recovery.",
                        "If the write stops, do not start the camera normally. Keep it in SAPP and use Recovery.",
                    ],
                );
                true
            } else {
                note(ui, theme::verify_fail(), t("Settings changed. Run the check again."));
                false
            }
        }
    }
}
