use super::*;
use eframe::App;
use std::fs;
use std::time::{Duration, Instant};
use crate::views::sapp_flash::{BAD_SETTINGS, DIFFERENCE, OTHER_AREA};
use zf_repacker_core::constants::{EG_PAYLOAD_SIZE, VERSION_SITES};

fn setup(ctx: &egui::Context, folder: &Path, language: &str) -> RepackerApp {
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut app = RepackerApp::from_prefs(
        &cc,
        UserPrefs {
            language: language.into(),
            reduce_motion: true,
            sapp_backup_dir: folder.display().to_string(),
            ..Default::default()
        },
        vec![],
        vec![],
    );
    app.sapp_bundle_error = None;
    app.sapp_bundle = Some(SappBundlePaths {
        python_bin: std::env::var_os("ZF_TEST_PYTHON")
            .map(PathBuf::from)
            .unwrap_or_else(|| if cfg!(windows) { "python" } else { "python3" }.into()),
        script_path: folder.join("fake.py"),
        sappled_path: folder.join("unused"),
        repacker_cli_path: folder.join("unused"),
        // Windows shows no step without this file, so name one that exists.
        sapp_cli_path: std::env::current_exe().unwrap(),
        work_dir: folder.into(),
    });
    app.set_tab(ActiveTab::SappFlash);
    app.sapp_detected_ports = detect_usb_sapp_ports().unwrap_or_default();
    app.sapp_tty_override = "test-only".into();
    app.sapp_recovery_mode = true;
    app.usb_step = UsbStep::Write;
    app
}

/// Unlock writing without a camera. The path is never read by these tests.
fn unlock(app: &mut RepackerApp, folder: &Path) {
    app.sapp_backup = Some(BackupInfo {
        dir: folder.join("zf-nor-backup-test"),
        version: None,
        stock: false,
    });
    app.sapp_verified = true;
}

/// Flash contents of the RAM camera in `test-sapp-recovery.py`: a firmware with one changed byte.
fn seed_camera(folder: &Path, eg: &Path) {
    let mut nor = vec![0u8; 128 << 20];
    nor[0] = 1;
    nor[0x0598_0000] = 1;
    let eg = fs::read(eg).unwrap();
    nor[0x16_0000..0x16_0000 + eg.len()].copy_from_slice(&eg);
    nor[0x17_0000] ^= 1;
    fs::write(folder.join("camera.nor"), nor).unwrap();
}

/// Pass every confirmation.
fn confirm(app: &mut RepackerApp, action: Review) {
    app.open_review(action);
    app.sapp_confirmed = true;
    app.sapp_final = true;
    app.image_works = (true, true);
}

fn finish(app: &mut RepackerApp, ctx: &egui::Context) {
    let start = Instant::now();
    while app.is_sapp_running() {
        if start.elapsed() > Duration::from_secs(90) {
            let job = app.sapp_job.as_ref().unwrap();
            panic!("{:?} still running: {:?}", job.kind, job.log_lines);
        }
        app.poll_workers(ctx);
        thread::sleep(Duration::from_millis(10));
    }
}

const FAKE_HELPER: &str = r#"
from pathlib import Path
import json,sys,hashlib,binascii
args=sys.argv
def value(key): return args[args.index(key)+1]
assert value('--tty')=='test-only'
if args[1]=='probe':
    print(json.dumps(dict(model='Zf',tty='test-only',supports_nor_pull=True),indent=2))
    sys.exit()
if args[1]=='backup':
    folder=Path(value('--backup-dir'))/'zf-nor-backup-test'
    folder.mkdir(exist_ok=True)
    nor=bytes(134217728)
    parts={'nor-bootloader-0x00000000.bin':nor[:0x160000],'eg-live-before.bin':nor[:79144343],'snor-user-0x05980000.bin':nor[:40370176],'nor-full-128m.bin':nor}
    sha={k:hashlib.sha256(v).hexdigest() for k,v in parts.items()}
    for k,v in parts.items(): (folder/k).write_bytes(v)
    val=dict(passed=True,backup_capture_verified=True,snor_user_non_blank=True,eg_valid=not Path('badeg').exists(),eg_found_version='02.02.00' if Path('old').exists() else '03.01.00',hw_full_nor_verified=True,
        full_nor_sha256=sha['nor-full-128m.bin'],bootloader_sha256=sha['nor-bootloader-0x00000000.bin'],
        eg_full_sha256=sha['eg-live-before.bin'],snor_user_sha256=sha['snor-user-0x05980000.bin'])
    backup=dict(backup_dir=str(folder),passed=True,validation_round1=val)
    (folder/'backup-receipt.json').write_text(json.dumps(backup))
    if not Path('nolist').exists():
        (folder/'SHA256.json').write_text(json.dumps(dict(files={k:dict(sha256=v,area='',purpose='',recovery=[]) for k,v in sha.items()})))
    if Path('damage').exists():
        with (folder/'snor-user-0x05980000.bin').open('r+b') as f: f.write(b'x')
    print('[VALIDATE ROUND 1 PASS]')
    print(json.dumps(backup,indent=2))
    sys.exit()
if args[1]=='verify-backup':
    session=Path(value('--backup-session'))
    data=(session/'nor-full-128m.bin').read_bytes()
    if Path('short').exists(): data=data[1:]  # a comparison that did not cover the whole camera
    result=dict(identical=True,bytes_compared=len(data),second_read_sha256=hashlib.sha256(data).hexdigest())
    (session/'backup-validation.json').write_text(json.dumps(result))
    print(json.dumps(result,indent=2))
    sys.exit()
assert args[1]=='flash-eg' and '--banks' not in args
assert '--skip-backup' in args and '--backup-session' not in args
data=Path(value('--eg')).read_bytes()
assert len(data)==79144343 and binascii.crc_hqx(data,0)==0
digest=hashlib.sha256(data).hexdigest()
extra={}
if '--snor' in args:
    snor=Path(value('--snor')).read_bytes()
    assert len(snor)==40370176
    extra=dict(target_snor_sha256=hashlib.sha256(snor).hexdigest(),snor_units_to_write=0 if Path('same').exists() else 1)
    if '--apply' in args: Path('snor-applied').write_text(extra['target_snor_sha256'])
Path('compared').write_text(str('--expected-rest' in args))
if '--apply' in args:
    assert '--expected-rest' not in args
    assert Path('reviewed').read_text()==digest
    if Path('refuse').exists():
        sys.exit('error: Another camera\nNothing was written to the camera.')
    if Path('stop').exists():
        sys.exit('error: USB connection lost\nThe camera now holds a mix of old and new firmware.')
    if Path('cut').exists():  # every block written, then the last comparison breaks off
        print('[AFTER WRITE] rest of the flash')
        sys.exit('error: USB connection lost\nAll units were written, but the final check could not be completed.')
    Path('applied').write_text(digest)
    print('[VALIDATE ROUND 2 PASS]')
else:
    if '--expected-rest' in args:  # as strict as the real helper
        assert value('--expected-rest')=='rest of the flash' and '--snor' not in args
        if Path('differs').exists(): sys.exit('error: '+Path('differs').read_text())
        print('[VALIDATE ROUND 2 PASS]')
    folder=Path(value('--backup-dir'))/'zf-recovery-test'
    folder.mkdir(exist_ok=True)
    with (folder/'camera-before-recovery-UNVERIFIED.bin').open('wb') as f: f.truncate(134217728)
    backup=dict(recovery_read=True,backup_dir=str(folder),passed=False,validation_round1=dict(passed=False))
    (folder/'recovery-read.json').write_text(json.dumps(backup))
    print('[PREFLIGHT OK]')
    Path('reviewed').write_text(digest)
    print(json.dumps(dict(backup=backup,protocol='sap1',
        applied=False,units_to_write=0 if Path('same').exists() else 2,target_eg_full_sha256=digest,**extra),indent=2))
"#;

#[test]
fn writing_mods_is_locked_until_the_backup_is_compared() {
    let root = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    let mark = |name: &str| root.path().join(name);
    app.set_recovery_mode(false);
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    assert!(app.probed() && app.usb_step == UsbStep::Backup);
    let locked = |app: &RepackerApp| {
        !app.step_open(UsbStep::Write) && app.flash_plan().is_none() && !app.sapp_verified
    };
    // No backup before the user says that the camera is fully working.
    app.start_sapp_backup(&ctx);
    assert!(!app.is_sapp_running() && locked(&app));
    app.camera_works = true;
    // A backup without its list of SHA-256 values does not count.
    fs::write(mark("nolist"), b"").unwrap();
    app.start_sapp_backup(&ctx);
    finish(&mut app, &ctx);
    assert!(app.sapp_backup.is_none() && locked(&app));
    fs::remove_file(mark("nolist")).unwrap();
    fs::remove_dir_all(mark("zf-nor-backup-test")).unwrap();
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.camera_works = true;
    // A firmware that is not valid does not count either.
    fs::write(mark("badeg"), b"").unwrap();
    app.start_sapp_backup(&ctx);
    finish(&mut app, &ctx);
    assert!(app.sapp_job.as_ref().unwrap().rejection.is_some_and(|r| r.contains("not valid")));
    assert!(app.sapp_backup.is_none() && locked(&app));
    fs::remove_file(mark("badeg")).unwrap();
    // Another valid version can be backed up and compared. Only the mods need C 3.01.
    fs::write(mark("old"), b"").unwrap();
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.camera_works = true;
    app.start_sapp_backup(&ctx);
    finish(&mut app, &ctx);
    finish(&mut app, &ctx);
    assert!(app.sapp_verified && !app.sapp_backup.as_ref().unwrap().takes_mods());
    app.sapp_stock_eg_path = mark("fake.py").display().to_string();
    assert!(app.flash_plan().is_none());
    app.sapp_backup.as_mut().unwrap().version = Some("03.01.00".into());
    assert!(app.flash_plan().is_some());
    app.sapp_stock_eg_path.clear();
    fs::remove_file(mark("old")).unwrap();
    app.usb_step = UsbStep::Backup;
    // A damaged file is found by the app itself, and nothing is compared.
    fs::write(mark("damage"), b"").unwrap();
    app.start_sapp_backup(&ctx);
    finish(&mut app, &ctx);
    assert!(app.sapp_backup.is_none() && !app.step_open(UsbStep::Verify) && locked(&app));
    fs::remove_file(mark("damage")).unwrap();
    // The comparison follows by itself. An incomplete one does not count.
    fs::write(mark("short"), b"").unwrap();
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.camera_works = true;
    app.start_sapp_backup(&ctx);
    finish(&mut app, &ctx);
    assert_eq!(app.sapp_job.as_ref().unwrap().kind, SappJobKind::VerifyBackup);
    assert!(app.sapp_backup.is_some() && locked(&app));
    fs::remove_file(mark("short")).unwrap();
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.start_sapp_verify(&ctx);
    finish(&mut app, &ctx);
    assert!(app.sapp_verified && app.step_open(UsbStep::Write));
    // Changing the saved file afterwards is noticed by a new comparison.
    let dir = app.sapp_backup.as_ref().unwrap().dir.clone();
    assert!(dir.join("backup-validation.json").is_file());
    // A new backup locks writing again.
    app.camera_works = true;
    fs::write(mark("damage"), b"").unwrap();
    app.start_sapp_backup(&ctx);
    assert!(locked(&app));
    finish(&mut app, &ctx);
    assert!(locked(&app));
}

#[test]
fn recovery_dry_run_and_one_shot_confirmation_with_fake_helper() {
    use std::io::{Seek, SeekFrom, Write};
    let root = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    // The stand-in uses temporary files only. Never invoke the device helper.
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    let path = root.path().join("selected.eg.bin");
    let mut file = fs::File::create(&path).unwrap();
    file.set_len(EG_PAYLOAD_SIZE as u64).unwrap();
    for v in VERSION_SITES {
        file.seek(SeekFrom::Start(v.offset as u64)).unwrap();
        file.write_all(b"Ver.03.01.02").unwrap();
    }
    let crc = zf_repacker_core::crypto::crc16_xmodem(&fs::read(&path).unwrap());
    file.seek(SeekFrom::End(0)).unwrap();
    file.write_all(&crc.to_be_bytes()).unwrap();
    app.sapp_recovery = Some(EgSource {
        path: path.clone(),
        expected: None,
        capture: None,
    });
    app.recovery_record = Some(path.clone());
    app.preflight(&ctx);
    assert!(app.sapp_job.is_none());
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    // Recovery goes straight to the choice of a saved firmware.
    assert!(app.probed() && app.usb_step == UsbStep::Write);
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    assert!(
        app.checked_write().is_some(),
        "{:?}",
        app.sapp_job.as_ref().unwrap().log_lines
    );
    let applied = root.path().join("applied");
    app.open_review(Review::Write);
    app.confirm_sapp_review(&ctx);
    assert!(!applied.exists() && !app.is_sapp_running());
    // One confirmation is not enough.
    app.open_review(Review::Write);
    app.sapp_confirmed = true;
    app.confirm_sapp_review(&ctx);
    assert!(!applied.exists() && !app.is_sapp_running());
    app.sapp_tty_override = "another-port".into();
    assert!(app.checked_write().is_none());
    app.sapp_tty_override = "test-only".into();
    confirm(&mut app, Review::Write);
    file.rewind().unwrap();
    file.write_all(&[1]).unwrap();
    app.confirm_sapp_review(&ctx);
    finish(&mut app, &ctx);
    assert!(app.sapp_job.as_ref().unwrap().rejection.is_some() && !applied.exists());
    assert!(!app.probed());
    file.rewind().unwrap();
    file.write_all(&[0]).unwrap();
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    // Every block is written, then the last comparison breaks off: compare again, write nothing.
    fs::write(root.path().join("cut"), "").unwrap();
    confirm(&mut app, Review::Write);
    app.confirm_sapp_review(&ctx);
    finish(&mut app, &ctx);
    assert!(app.write_failed() && !applied.exists());
    assert_eq!(app.recheck.as_ref().map(|r| &r.source.path), Some(&path));
    app.start_recheck();
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    fs::write(root.path().join("differs"), DIFFERENCE).unwrap();
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    assert!(app.rechecking() && app.write_failed());
    confirm(&mut app, Review::Write);
    app.confirm_sapp_review(&ctx);
    assert!(!app.is_sapp_running() && !applied.exists(), "a second check never writes");
    app.enter_recovery(false);
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    fs::remove_file(root.path().join("cut")).unwrap();
    app.sapp_recovery = Some(EgSource { path: path.clone(), expected: None, capture: None });
    app.recovery_record = Some(path.clone());
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    confirm(&mut app, Review::Write);
    app.confirm_sapp_review(&ctx);
    finish(&mut app, &ctx);
    assert!(app.write_finished());
    assert!(applied.exists() && app.sapp_job.as_ref().unwrap().round2_passed);
    assert!(!app.sapp_confirmed && app.sapp_review.is_none() && app.checked_write().is_none());
}

/// What Check again needs lives and dies as a whole, and only that check hands it to the helper.
#[test]
fn check_again_confirms_everything_or_leads_to_recovery() {
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    let (eg, snor) = write_backup(root.path());
    // Its receipt is that of a real backup, but the file was cut off.
    let refused = root.path().join("refused").join("eg-live-before.bin");
    fs::create_dir(refused.parent().unwrap()).unwrap();
    fs::copy(root.path().join("backup-receipt.json"), refused.with_file_name("backup-receipt.json")).unwrap();
    fs::write(&refused, "cut off").unwrap();
    assert!(EgSource::stock(refused.clone()).read_from_camera());
    let mark = |name: &str, text: Option<&str>| match text {
        Some(text) => fs::write(root.path().join(name), text).unwrap(),
        None => _ = fs::remove_file(root.path().join(name)),
    };
    let compared = || fs::read_to_string(root.path().join("compared")).unwrap() == "True";
    let check = |app: &mut RepackerApp| {
        app.start_sapp_probe(&ctx);
        finish(app, &ctx);
        app.preflight(&ctx);
        finish(app, &ctx);
    };
    let recover = |app: &mut RepackerApp, settings: bool| {
        mark("same", None);
        app.enter_recovery(settings);
        app.pick_eg(&eg);
        if settings {
            app.pick_snor(&snor);
        }
        check(app);
        assert!(!compared());
        confirm(app, Review::Write);
        app.confirm_sapp_review(&ctx);
        finish(app, &ctx);
    };
    // Every block is written, then the final check breaks off.
    let cut = |app: &mut RepackerApp, settings: bool| {
        mark("cut", Some(""));
        recover(app, settings);
        mark("cut", None);
        assert!(app.write_failed() && app.write_marker().is_file());
        assert_eq!(app.recheck.is_some(), !settings);
    };
    let check_again = |app: &mut RepackerApp, differs: Option<&str>| {
        mark("differs", differs);
        mark("same", differs.is_none().then_some(""));
        app.start_recheck();
        // Another language drops the result of a check, but not what it has to compare.
        app.language_changed();
        // Neither does a file that the app refuses.
        app.pick_eg(&refused);
        assert!(app.sapp_pick.as_ref().is_some_and(|(good, _)| !good) && app.rechecking());
        check(app);
        assert!(compared());
    };

    // The same difference again: no headline of a passed check, and the camera can be read once more.
    cut(&mut app, false);
    check_again(&mut app, Some(DIFFERENCE));
    let shown = texts(&mut app, &ctx);
    assert!(app.write_failed() && !app.write_finished() && app.write_marker().is_file());
    assert!(shown.contains("The camera differs from the new firmware.") && shown.contains("Check again"), "{shown}");
    assert!(!shown.contains("Check passed") && !shown.contains("Unplug USB-C"), "{shown}");
    // All is equal: done, also in another language, and nothing is left to check again.
    check_again(&mut app, None);
    for _ in 0..2 {
        assert!(app.write_finished() && app.recheck.is_none() && !app.write_marker().exists());
        assert!(texts(&mut app, &ctx).contains("Done. The new firmware is on the camera."));
        app.language_changed();
    }
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.preflight(&ctx);
    assert!(!app.is_sapp_running() && !app.write_finished());

    // Everything that leads elsewhere drops it, and no other check compares with the old write.
    let leave: [fn(&mut RepackerApp, &Path); 5] = [
        |app, eg| {
            app.start_recheck();
            app.pick_eg(eg);
        },
        |app, _| app.set_recovery_mode(false),
        |app, _| app.resume_recovery(),
        |app, _| app.enter_recovery(true),
        |app, _| app.refresh_sapp_backup_status(),
    ];
    for leave in leave {
        cut(&mut app, false);
        leave(&mut app, &eg);
        assert!(app.recheck.is_none() && !app.rechecking());
        app.enter_recovery(false);
        app.pick_eg(&eg);
        check(&mut app);
        assert!(app.checked_write().is_some() && !compared());
    }
    cut(&mut app, false);
    recover(&mut app, false);
    assert!(app.write_finished() && app.recheck.is_none(), "a new write");

    // A write with settings whose check could not run has only one way on.
    cut(&mut app, true);
    assert!(app.settings_open.is_some());
    let shown = texts(&mut app, &ctx);
    assert!(shown.contains("choose both files again") && !shown.contains("Check again"), "{shown}");
    app.resume_recovery();
    assert!(app.snor_caution.take().is_some());
    recover(&mut app, true);
    assert!(app.write_finished() && app.settings_open.is_none());

    // A wider difference: no success, no other check, and an area that recovery never writes is remembered.
    let both = format!("{BAD_SETTINGS}\nThere is also a difference outside the firmware and the settings.");
    for (error, settings, outside, title) in [
        (BAD_SETTINGS, true, false, "The settings may be wrong."),
        (OTHER_AREA, false, true, "An area outside the firmware differs."),
        (both.as_str(), true, true, "The settings may be wrong."),
    ] {
        cut(&mut app, false);
        check_again(&mut app, Some(error));
        assert!(app.write_failed() && app.recheck.is_none() && app.write_marker().is_file(), "{error}");
        assert_eq!((app.settings_open.is_some(), app.outside_differs), (settings, outside), "{error}");
        let shown = texts(&mut app, &ctx);
        assert!(shown.contains(title) && shown.contains("Start recovery"), "{shown}");
        assert_eq!(shown.contains("but not that area"), outside, "{shown}");
        for wrong in ["Check again", "Check passed", "Unplug USB-C", "The camera differs from the new firmware."] {
            assert!(!shown.contains(wrong), "{wrong}: {shown}");
        }
        app.resume_recovery();
        assert_eq!(app.snor_caution.take().is_some(), settings);
        recover(&mut app, settings);
        let done = texts(&mut app, &ctx);
        // The same again when there is nothing to write.
        mark("same", Some(""));
        app.enter_recovery(false);
        app.pick_eg(&eg);
        check(&mut app);
        let equal = texts(&mut app, &ctx);
        for shown in [&done, &equal] {
            assert_eq!(shown.contains("This area was not repaired and may still differ."), outside, "{shown}");
        }
        assert_eq!(done.contains("Done. The new firmware is on the camera."), !outside, "{done}");
        assert_eq!(equal.contains("already has exactly this firmware"), !outside, "{equal}");
        assert!(!app.write_marker().exists());
    }
}

/// A small valid EG file for the stand-in helper.
fn write_eg(path: &Path) {
    let mut raw = vec![0u8; EG_PAYLOAD_SIZE];
    for v in VERSION_SITES {
        raw[v.offset..v.offset + 12].copy_from_slice(b"Ver.03.01.02");
    }
    let crc = zf_repacker_core::crypto::crc16_xmodem(&raw);
    raw.extend(crc.to_be_bytes());
    fs::write(path, raw).unwrap();
}

#[test]
fn snor_is_only_written_by_the_advanced_recovery() {
    let root = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    let (eg, snor) = write_backup(root.path());
    let mut raw = fs::read(&snor).unwrap();
    app.enter_recovery(false);
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.pick_eg(&eg);
    app.pick_snor(&snor);
    // The normal recovery ignores SNOR completely.
    assert!(app.flash_plan().unwrap().snor.is_none());
    // The advanced one waits for both files and always writes single blocks.
    app.enter_recovery(true);
    assert!(app.snor_mode && app.usb_step == UsbStep::Write && app.flash_plan().is_none());
    app.pick_eg(&eg);
    assert!(app.flash_plan().is_none());
    app.pick_snor(&eg);
    assert!(matches!(app.snor_pick, Some((false, _))) && app.flash_plan().is_none());
    app.pick_snor(&snor);
    let plan = app.flash_plan().unwrap();
    assert!(plan.build.is_none() && plan.backup.is_none());
    assert_eq!(plan.total_units(), 1824);
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    assert_eq!(app.checked_write().unwrap().snor_units, Some(1));
    // A file that changes after the check is refused, and nothing is written.
    raw[2] = 2;
    fs::write(&snor, &raw).unwrap();
    confirm(&mut app, Review::Write);
    app.confirm_sapp_review(&ctx);
    finish(&mut app, &ctx);
    let applied = root.path().join("snor-applied");
    assert!(app.sapp_job.as_ref().unwrap().rejection.is_some() && !applied.exists());
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.usb_step = UsbStep::Write;
    app.pick_snor(&snor);
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    confirm(&mut app, Review::Write);
    app.confirm_sapp_review(&ctx);
    finish(&mut app, &ctx);
    assert!(app.write_finished() && applied.exists());
    assert!(!app.write_marker().exists(), "a confirmed write needs no warning");
    // Leaving through any other page ends the recovery.
    app.set_tab(ActiveTab::ModStudio);
    assert!(!app.sapp_recovery_mode && !app.snor_mode && app.sapp_snor.is_none());
}

/// The two files of an advanced recovery, and the record that a camera held this firmware.
fn write_backup(folder: &Path) -> (PathBuf, PathBuf) {
    let eg = folder.join("eg-live-before.bin");
    write_eg(&eg);
    let receipt = serde_json::json!({"validation_round1": {
        "passed": true, "eg_full_sha256": zf_repacker_core::crypto::sha256_hex(&fs::read(&eg).unwrap()),
    }});
    fs::write(folder.join("backup-receipt.json"), receipt.to_string()).unwrap();
    let snor = folder.join("snor-user-0x05980000.bin");
    let mut raw = vec![0u8; 40_370_176];
    raw[1] = 1;
    fs::write(&snor, &raw).unwrap();
    (eg, snor)
}

/// Settings that were half written stay open until settings are confirmed, not only the firmware.
#[test]
fn half_written_settings_stay_open_until_they_are_confirmed() {
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    let (eg, snor) = write_backup(root.path());
    let mark = |name: &str, on: bool| {
        let path = root.path().join(name);
        if on { fs::write(path, "").unwrap() } else { fs::remove_file(path).unwrap() }
    };
    // Choose the files and check them. Then write, if the check found a difference.
    let run = |app: &mut RepackerApp, settings: bool| {
        app.enter_recovery(settings);
        app.usb_step = UsbStep::Connect;
        app.start_sapp_probe(&ctx);
        finish(app, &ctx);
        app.pick_eg(&eg);
        if settings {
            app.pick_snor(&snor);
        }
        app.preflight(&ctx);
        finish(app, &ctx);
        if app.checked_write().unwrap().units > 0 {
            confirm(app, Review::Write);
            app.confirm_sapp_review(&ctx);
            finish(app, &ctx);
        }
    };
    let note = |app: &RepackerApp| fs::read_to_string(app.write_marker()).ok().map(|t| t.contains("SNOR"));
    let shows = |app: &mut RepackerApp, label: &str| {
        let mut frame = eframe::Frame::_new_kittest();
        let mut found = false;
        for _ in 0..3 {
            app.sapp_last_port_scan = Instant::now();
            let screen = egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.));
            let input = egui::RawInput { screen_rect: Some(screen), ..Default::default() };
            let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
            found = output.shapes.iter().any(|s| matches!(&s.shape,
                egui::Shape::Text(text) if text.galley.text().contains(label)));
        }
        found
    };
    const LEFT: &str = "may still be half-written";

    // A firmware write that stops, then an attempt with settings that wrote nothing.
    mark("stop", true);
    run(&mut app, false);
    assert_eq!(note(&app), Some(false));
    mark("refuse", true);
    run(&mut app, true);
    assert_eq!(note(&app), Some(false), "no settings were written");
    mark("refuse", false);
    // The advanced recovery stops. No attempt with the firmware alone forgets the settings.
    run(&mut app, true);
    assert!(app.write_failed() && note(&app) == Some(true));
    mark("refuse", true);
    run(&mut app, false);
    assert_eq!(note(&app), Some(true));
    mark("refuse", false);
    run(&mut app, false);
    assert!(app.write_failed() && note(&app) == Some(true));
    mark("stop", false);
    run(&mut app, false);
    assert!(app.write_finished() && note(&app) == Some(true));
    assert!(shows(&mut app, LEFT) && !shows(&mut app, "Switch the camera on"));
    mark("same", true);
    run(&mut app, false);
    assert!(app.checked_write().is_some() && note(&app) == Some(true));
    assert!(shows(&mut app, LEFT) && !shows(&mut app, "already has exactly this firmware"));
    mark("same", false);
    // Written completely, but not compared: the second check proves nothing about the earlier settings.
    mark("cut", true);
    run(&mut app, false);
    app.start_recheck();
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    mark("same", true);
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    assert!(app.recheck.is_none() && app.write_finished() && note(&app) == Some(true));
    assert!(shows(&mut app, LEFT));
    // Start recovery leads to the advanced one, through its own question.
    app.resume_recovery();
    assert_eq!(app.snor_caution, Some(false));
    // Settings that were compared close the case.
    run(&mut app, true);
    assert!(app.checked_write().is_some() && note(&app).is_none() && app.settings_open.is_none());
    // So does a confirmed write of them.
    app.snor_caution = None;
    mark("same", false);
    mark("cut", false);
    mark("stop", true);
    run(&mut app, true);
    assert_eq!(note(&app), Some(true));
    mark("stop", false);
    run(&mut app, true);
    assert!(app.write_finished() && note(&app).is_none() && app.settings_open.is_none());
    assert!(shows(&mut app, "Switch the camera on"));
}

#[test]
fn half_written_settings_survive_a_restart_and_a_new_folder() {
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let start = |folder: &Path| {
        let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
        app.open_folder(&ctx, folder);
        app
    };
    let old = start(root.path()).write_marker();
    // An older app wrote the same one line for the firmware alone and for settings.
    fs::write(&old, "The app started to write to the camera.\n").unwrap();
    let mut app = start(root.path());
    assert!(app.unfinished_write && app.settings_open.is_none() && app.older_note.is_some());
    app.resume_recovery();
    assert!(app.sapp_recovery_mode && !app.snor_mode && app.snor_caution.is_none() && !app.unfinished_write);

    let firmware = Note { settings: None, older: None, boot: false };
    app.note_open_write(&firmware).unwrap();
    let mut app = start(root.path());
    assert!(app.unfinished_write && app.older_note.is_none() && app.open_write() == Some(firmware));

    let settings = Note { settings: Some("20261223-101500".into()), older: None, boot: false };
    app.note_open_write(&settings).unwrap();
    let mut app = start(root.path());
    assert!(app.unfinished_write && app.settings_open == settings.settings);
    app.resume_recovery();
    assert!(app.snor_caution.is_some() && app.unfinished_write, "Go back returns to the question");
    // The note moves to a new folder, and never disappears if it is the same one.
    let other = root.path().join("other");
    fs::create_dir(&other).unwrap();
    app.unfinished_write = false;
    app.set_backup_folder(&other);
    assert!(!old.exists() && !app.unfinished_write && app.open_write() == Some(settings.clone()));
    app.set_backup_folder(&other.join("../other"));
    assert!(app.write_marker().is_file() && !app.unfinished_write);
    let mut app = start(&other);
    assert!(app.unfinished_write && app.settings_open == settings.settings);
    app.forget_unfinished_write();
    assert!(app.settings_open.is_none() && app.open_write().is_none());

    // A folder that holds a note of its own is asked about, as at a start.
    let third = root.path().join("third");
    fs::create_dir(&third).unwrap();
    fs::write(third.join(WRITE_NOTE), format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}20261224-090000\n")).unwrap();
    app.set_backup_folder(&third);
    assert!(app.unfinished_write && app.settings_open.as_deref() == Some("20261224-090000"));
    // Both open: the earlier start counts.
    app.note_open_write(&settings).unwrap();
    fs::write(other.join(WRITE_NOTE), format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}20261224-090000\n")).unwrap();
    app.unfinished_write = false;
    app.set_backup_folder(&other);
    assert!(app.unfinished_write && app.settings_open == settings.settings);

    // Confirmed while the drive is away: the note must not come back with the drive.
    let away = root.path().join("away");
    fs::rename(&other, &away).unwrap();
    app.forget_unfinished_write();
    assert!(app.open_write().is_none());
    fs::rename(&away, &other).unwrap();
    assert!(app.open_write().is_none() && !other.join(WRITE_NOTE).exists());
    // A new note there is not taken for the old one.
    fs::rename(&other, &away).unwrap();
    app.forget_unfinished_write();
    fs::rename(&away, &other).unwrap();
    app.note_open_write(&settings).unwrap();
    assert!(app.open_write() == Some(settings));
}

/// A backup made while settings may be half-written would confirm them by itself.
#[test]
fn settings_saved_after_the_stopped_write_are_refused() {
    use std::time::SystemTime;
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    // The form and the clock of the session folders, which the helper names with Python.
    let python = &app.sapp_bundle.as_ref().unwrap().python_bin;
    let stamp = || crate::platform::local_stamp(SystemTime::now());
    let before = stamp();
    let output = std::process::Command::new(python)
        .args(["-c", "from datetime import datetime; print(datetime.now().strftime('%Y%m%d-%H%M%S'))"])
        .output()
        .unwrap();
    let helper = String::from_utf8(output.stdout).unwrap().trim().to_owned();
    assert!(before <= helper && helper <= stamp(), "{before} {helper}");

    let (_, snor) = write_backup(root.path());
    let session = |name: &str| {
        let dir = root.path().join(name);
        fs::create_dir(&dir).unwrap();
        fs::copy(&snor, dir.join("snor-user-0x05980000.bin")).unwrap();
        dir.join("snor-user-0x05980000.bin")
    };
    let good = session("zf-nor-backup-20261223-101459-01");
    let earlier = SystemTime::now() - Duration::from_secs(20 * 365 * 24 * 3600);
    fs::File::options().write(true).open(&good).unwrap().set_modified(earlier).unwrap();
    let same = session("zf-recovery-20261223-101500");
    let later = session("zf-nor-backup-20261224-080000");
    let note = root.path().join(WRITE_NOTE);
    fs::write(&note, format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}20261223-101500\n")).unwrap();
    app.open_folder(&ctx, root.path());
    app.pick_snor(&later);
    let (ok, text) = app.snor_pick.clone().unwrap();
    assert!(!ok && text.contains("may be incomplete") && app.sapp_snor.is_none(), "{text}");
    assert!(app.backup_age(&later) == BackupAge::After && app.snor_unclear.is_none());
    // Named at the start of the write, but its file is from after it.
    assert_eq!(app.backup_age(&same), BackupAge::Unclear);
    app.pick_snor(&good);
    assert!(app.snor_pick.as_ref().unwrap().0 && app.sapp_snor.is_some());

    // A note without the time counts from when the file was written.
    fs::write(&note, format!("x\n{SETTINGS_NOTE}")).unwrap();
    app.open_folder(&ctx, root.path());
    let since = app.settings_open.clone().unwrap();
    assert!(since[..15] >= *before && since[..15] <= *stamp(), "{since}");
    assert!(app.backup_age(&session("zf-nor-backup-20990101-000000")) != BackupAge::Before);
    app.forget_unfinished_write();
    assert_eq!(app.backup_age(&later), BackupAge::Before);
}

/// A write that started an hour ago, and backups dated around it.
#[test]
fn backup_dates_are_before_after_or_unclear() {
    use std::time::SystemTime;
    use BackupAge::{After, Before, Unclear};
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    let (_, snor) = write_backup(root.path());
    let ago = |hours: u64| SystemTime::now() - Duration::from_secs(hours * 3600);
    let start = ago(48);
    let name = |time| crate::platform::local_stamp(time);
    // Named and written: both earlier, both later, and the two mixed cases.
    let before = dated_backup(root.path(), &snor, &name(ago(96)), ago(96));
    let after = dated_backup(root.path(), &snor, &name(ago(1)), ago(1));
    // A copy that did not keep the file time, or a name from another time zone.
    let copied = dated_backup(root.path(), &snor, &name(ago(95)), ago(2));
    let zone = dated_backup(root.path(), &snor, &name(ago(3)), ago(94));
    // The same second as the start is not later.
    let same = dated_backup(root.path(), &snor, &name(start), start);
    let gone = root.path().join(format!("zf-nor-backup-{}", name(ago(96)))).join("gone.bin");
    let note = root.path().join(WRITE_NOTE);
    let mut ages = |text: &[u8]| {
        fs::write(&note, text).unwrap();
        fs::File::options().write(true).open(&note).unwrap().set_modified(start).unwrap();
        app.show_note(None);
        let found = app.open_write();
        app.show_note(found.as_ref());
        [&before, &same, &after, &copied, &zone, &gone].map(|p| app.backup_age(p))
    };
    let known = [Before, Before, After, Unclear, Unclear, Unclear];
    let full = format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}{}\n", started(start));
    assert_eq!(ages(full.as_bytes()), known);
    assert_eq!(ages(full.replace('\n', "\r\n").as_bytes()), known, "CRLF");
    // The line with the start is enough to mark a note with settings.
    assert_eq!(ages(format!("{SINCE_NOTE}{}", started(start)).as_bytes()), known);
    // Without seconds the file time is compared as the names are.
    assert_eq!(ages(format!("{SINCE_NOTE}{}\n", name(start)).as_bytes()), known);
    // A v0.5.6 note does not say whether settings were written.
    let old = [Before, Before, Unclear, Unclear, Unclear, Unclear];
    assert_eq!(ages(b"The app started to write to the camera.\n"), old);
    assert_eq!(ages(b""), old, "empty");
    assert_eq!(ages(format!("x\r\n{FIRMWARE_NOTE}").replace('\n', "\r\n").as_bytes()), [Before, Before, Before, Before, Before, Before]);
    for bad in ["soon", "", "20261223", "20261223-10150x", "20261223-101500 x", "2026\u{e9}223-101500"] {
        assert_eq!(ages(format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}{bad}\n").as_bytes()), [Unclear; 6], "{bad:?}");
        assert_eq!(ages(format!("x\n{OLDER_NOTE}{bad}\n").as_bytes()), [Unclear; 6], "older {bad:?}");
    }
    // A later write does not hide that an earlier start is unknown.
    let joined = Note { settings: Some("soon".into()), older: None, boot: false }
        .and(Note { settings: Some(started(start)), older: None, boot: false });
    assert_eq!(joined.settings.as_deref(), Some("soon"));
}

/// An unclear backup is used only after a yes for that one file.
#[test]
fn an_unclear_backup_is_confirmed_file_by_file() {
    use std::time::SystemTime;
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    let (eg, snor) = write_backup(root.path());
    let ago = |hours: u64| SystemTime::now() - Duration::from_secs(hours * 3600);
    let name = |time| crate::platform::local_stamp(time);
    let good = dated_backup(root.path(), &snor, &name(ago(96)), ago(96));
    let first = dated_backup(root.path(), &snor, &name(ago(95)), ago(2));
    let second = dated_backup(root.path(), &snor, &name(ago(94)), ago(2));
    // Without any note nothing is asked.
    app.enter_recovery(true);
    app.pick_snor(&first);
    assert!(app.sapp_snor.is_some() && app.snor_unclear.is_none());

    let note = root.path().join(WRITE_NOTE);
    fs::write(&note, format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}{}\n", started(ago(48)))).unwrap();
    let found = app.open_write();
    app.show_note(found.as_ref());
    app.enter_recovery(true);
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.pick_eg(&eg);
    app.pick_snor(&good);
    assert!(app.sapp_snor.is_some() && app.snor_unclear.is_none(), "{:?}", app.snor_pick);
    assert!(app.flash_plan().is_some(), "{:?} {:?} {} {}", app.sapp_pick, app.selected_tty(), app.probed(), app.backup_folder_valid());
    // Unclear: nothing is chosen until the yes, and nothing can be written.
    app.pick_snor(&first);
    let (ok, text) = app.snor_pick.clone().unwrap();
    assert!(!ok && text.contains("unclear"), "{text}");
    assert!(app.sapp_snor.is_none() && app.flash_plan().is_none());
    app.snor_unclear.as_mut().unwrap().1 = true;
    // Another file starts over.
    app.pick_snor(&second);
    assert!(matches!(&app.snor_unclear, Some((s, false)) if s.path == second));
    app.confirm_unclear_snor();
    assert!(app.sapp_snor.is_none(), "not ticked");
    app.snor_unclear.as_mut().unwrap().1 = true;
    app.confirm_unclear_snor();
    assert!(app.snor_unclear.is_none() && app.snor_pick.as_ref().unwrap().0);
    assert_eq!(app.flash_plan().unwrap().snor.unwrap().path, second);
    // The yes is not remembered.
    app.pick_snor(&second);
    assert!(app.sapp_snor.is_none() && matches!(app.snor_unclear, Some((_, false))));
    app.pick_snor(&good);
    assert!(app.sapp_snor.is_some() && app.snor_unclear.is_none());
    // A file that fails another check is refused, not offered.
    fs::write(&second, b"short").unwrap();
    app.pick_snor(&second);
    assert!(app.snor_unclear.is_none() && !app.snor_pick.as_ref().unwrap().0);
    app.pick_snor(&first);
    app.set_recovery_mode(false);
    assert!(app.snor_unclear.is_none());
    // The firmware alone is never held back by the note.
    app.enter_recovery(false);
    app.pick_eg(&eg);
    assert!(app.flash_plan().is_some_and(|p| p.snor.is_none()));
}

/// Without a dated folder only the file time speaks.
#[test]
fn a_backup_outside_a_dated_folder_counts_by_its_file_time() {
    use std::time::SystemTime;
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    let (_, snor) = write_backup(root.path());
    let ago = |hours: u64| SystemTime::now() - Duration::from_secs(hours * 3600);
    let renamed = |name: &str, time| {
        let dir = root.path().join(name);
        fs::create_dir(&dir).unwrap();
        let copy = dir.join("snor-user-0x05980000.bin");
        fs::copy(&snor, &copy).unwrap();
        fs::File::options().write(true).open(&copy).unwrap().set_modified(time).unwrap();
        copy
    };
    let (older, after) = (renamed("older", ago(96)), renamed("after", ago(1)));
    let gone = root.path().join("older").join("gone.bin");
    let note = root.path().join(WRITE_NOTE);
    fs::write(&note, format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}{}\n", started(ago(48)))).unwrap();
    let found = app.open_write();
    app.show_note(found.as_ref());
    assert_eq!(app.backup_age(&older), BackupAge::Before);
    assert_eq!(app.backup_age(&after), BackupAge::Unclear);
    assert_eq!(app.backup_age(&gone), BackupAge::Unclear);

    // A note that cannot be read, or a file without a time, says nothing about the start.
    fs::write(&note, b"\xff\xfe").unwrap();
    let found = app.open_write();
    app.show_note(found.as_ref());
    assert_eq!(app.backup_age(&older), BackupAge::Unclear);
    assert!(super::split_time(&super::written(&gone)).is_none());
}

/// A refused file leaves the earlier choice, and a declined one leaves no message.
#[test]
fn a_refused_or_declined_settings_file_does_not_speak_for_the_chosen_one() {
    use std::time::SystemTime;
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    let (_, snor) = write_backup(root.path());
    let ago = |hours: u64| SystemTime::now() - Duration::from_secs(hours * 3600);
    let name = |time| crate::platform::local_stamp(time);
    let good = dated_backup(root.path(), &snor, &name(ago(96)), ago(96));
    let after = dated_backup(root.path(), &snor, &name(ago(1)), ago(1));
    let unclear = dated_backup(root.path(), &snor, &name(ago(95)), ago(2));
    let note = root.path().join(WRITE_NOTE);
    fs::write(&note, format!("x\n{SETTINGS_NOTE}{SINCE_NOTE}{}\n", started(ago(48)))).unwrap();
    let found = app.open_write();
    app.show_note(found.as_ref());
    app.enter_recovery(true);
    app.pick_snor(&good);
    app.pick_snor(&after);
    let (ok, text) = app.snor_pick.clone().unwrap();
    assert!(!ok && text.starts_with(&crate::prefs::portable_path(&after)), "{text}");
    assert!(app.sapp_snor.as_ref().is_some_and(|s| s.path == good));

    app.pick_snor(&unclear);
    app.agreed = true;
    app.folder_chosen = true;
    app.unfinished_write = false;
    let mut frame = eframe::Frame::_new_kittest();
    for i in 0..3 {
        let mut input = egui::RawInput {
            screen_rect: Some(egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1024., 800.))),
            ..Default::default()
        };
        if i == 2 {
            input.events.push(egui::Event::Key {
                key: egui::Key::Escape,
                physical_key: None,
                pressed: true,
                repeat: false,
                modifiers: egui::Modifiers::NONE,
            });
        }
        app.sapp_last_port_scan = Instant::now();
        let _ = ctx.run(input, |ctx| app.update(ctx, &mut frame));
    }
    assert!(app.snor_unclear.is_none() && app.snor_pick.is_none(), "{:?}", app.snor_pick);
}

/// A backup folder named for the time `named`, whose files were written at `written`.
fn dated_backup(root: &Path, snor: &Path, named: &str, written: std::time::SystemTime) -> PathBuf {
    let dir = root.join(format!("zf-nor-backup-{named}"));
    fs::create_dir(&dir).unwrap();
    let copy = dir.join("snor-user-0x05980000.bin");
    fs::copy(snor, &copy).unwrap();
    fs::File::options().write(true).open(&copy).unwrap().set_modified(written).unwrap();
    copy
}

/// An advanced recovery that breaks off in the middle of the write.
fn break_advanced_recovery(app: &mut RepackerApp, ctx: &egui::Context, eg: &Path, snor: &Path) {
    app.enter_recovery(true);
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(ctx);
    finish(app, ctx);
    app.pick_eg(eg);
    app.pick_snor(snor);
    assert!(app.sapp_snor.is_some(), "{:?}", app.snor_pick);
    app.preflight(ctx);
    finish(app, ctx);
    confirm(app, Review::Write);
    app.confirm_sapp_review(ctx);
    finish(app, ctx);
    assert!(app.write_failed() && app.settings_open.is_some());
}

/// The name and the file time of a backup can disagree. Then the user decides.
/// One backup and one write must not lose that backup.
#[test]
fn the_backup_of_a_broken_write_stays_usable_and_a_later_one_does_not() {
    use std::time::SystemTime;
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    fs::write(root.path().join("stop"), "").unwrap();
    let (eg, snor) = write_backup(root.path());
    let hour_ago = SystemTime::now() - Duration::from_secs(3600);
    let before = dated_backup(root.path(), &snor, &crate::platform::local_stamp(hour_ago), hour_ago);
    break_advanced_recovery(&mut app, &ctx, &eg, &before);
    assert_eq!(app.backup_age(&before), BackupAge::Before);
    // Its name, for example from another time zone, is before the write. Its file time is not.
    let minute_on = SystemTime::now() + Duration::from_secs(60);
    let later = dated_backup(root.path(), &snor, "20000101-000000", minute_on);
    app.open_folder(&ctx, root.path());
    assert_eq!(app.backup_age(&later), BackupAge::Unclear);
    assert_eq!(app.backup_age(&before), BackupAge::Before);
    let (beside_eg, _) = write_backup(later.parent().unwrap());
    fs::File::options().write(true).open(&later).unwrap().set_modified(minute_on).unwrap();
    let after = dated_backup(root.path(), &snor, &crate::platform::local_stamp(minute_on), minute_on);
    let (after_eg, _) = write_backup(after.parent().unwrap());
    fs::File::options().write(true).open(&after).unwrap().set_modified(minute_on).unwrap();
    let shows = |app: &mut RepackerApp, eg: &Path, label: &str| {
        app.enter_recovery(true);
        app.pick_eg(eg);
        app.usb_step = UsbStep::Write;
        let mut frame = eframe::Frame::_new_kittest();
        let mut found = false;
        for _ in 0..3 {
            app.sapp_last_port_scan = Instant::now();
            // As wide as the page of a 640 by 450 window, and tall enough to need no scrolling.
            let screen = egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1024., 2000.));
            let input = egui::RawInput { screen_rect: Some(screen), ..Default::default() };
            let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
            found = output.shapes.iter().any(|s| matches!(&s.shape,
                egui::Shape::Text(text) if text.galley.text().contains(label)
                    && !text.galley.elided
                    && text.visual_bounding_rect().left() >= 0.
                    && text.visual_bounding_rect().right() <= screen.right()));
        }
        found
    };
    app.agreed = true;
    app.folder_chosen = true;
    app.unfinished_write = false;
    assert!(shows(&mut app, &after_eg, "may be incomplete"));
    assert!(!shows(&mut app, &after_eg, "Use SNOR from the same backup"));
    assert!(shows(&mut app, &beside_eg, "Use SNOR from the same backup"));
    // The firmware alone can still be recovered with the file beside it.
    app.enter_recovery(false);
    app.pick_eg(&later.with_file_name("none.bin"));
    app.pick_eg(&eg);
    assert!(app.sapp_recovery.is_some());
    app.forget_unfinished_write();
    assert_eq!(app.backup_age(&later), BackupAge::Before);
}

/// A note of an older app has no time in it. The time it was written must survive later writes.
#[test]
fn a_write_of_an_older_app_keeps_its_own_start_time() {
    use std::time::SystemTime;
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(root.path().join("fake.py"), FAKE_HELPER).unwrap();
    fs::write(root.path().join("stop"), "").unwrap();
    let (eg, snor) = write_backup(root.path());
    let ago = |hours: u64| SystemTime::now() - Duration::from_secs(hours * 3600);
    let session = |hours| {
        dated_backup(root.path(), &snor, &crate::platform::local_stamp(ago(hours)), ago(hours))
    };
    let (before, between) = (session(72), session(24));
    let note = root.path().join(WRITE_NOTE);
    fs::write(&note, "The app started to write to the camera.\n").unwrap();
    let old = ago(48);
    fs::File::options().write(true).open(&note).unwrap().set_modified(old).unwrap();
    // As at a start, without loading the preferences of that folder.
    let found = app.open_write();
    app.show_note(found.as_ref());
    assert!(app.older_note.is_some());
    // A write of the firmware alone rewrites the note and must not move the time.
    app.enter_recovery(false);
    app.usb_step = UsbStep::Connect;
    app.start_sapp_probe(&ctx);
    finish(&mut app, &ctx);
    app.pick_eg(&eg);
    app.preflight(&ctx);
    finish(&mut app, &ctx);
    confirm(&mut app, Review::Write);
    app.confirm_sapp_review(&ctx);
    finish(&mut app, &ctx);
    assert!(app.write_failed() && app.older_note.is_some() && app.settings_open.is_none());
    break_advanced_recovery(&mut app, &ctx, &eg, &before);
    let since = app.settings_open.clone().unwrap();
    assert!(since.starts_with(&crate::platform::local_stamp(old)), "{since}");
    assert_eq!(app.backup_age(&between), BackupAge::After);
    assert_eq!(app.backup_age(&before), BackupAge::Before);
}

/// After the check of a broken write, the same file chosen by hand can be written again.
#[test]
#[ignore = "set ZF_TEST_MODDED to one real modded EG, or Nikon's original C 3.01"]
fn a_file_chosen_again_after_a_broken_write_can_be_restored() {
    let file = PathBuf::from(std::env::var_os("ZF_TEST_MODDED").unwrap());
    let work = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    for advanced in [false, true] {
        app.recheck = Some(Recheck { source: EgSource::stock(file.clone()), rest: String::new() });
        app.start_recheck();
        assert!(app.rechecking());
        app.enter_recovery(advanced);
        app.pick_eg(&file);
        // With a backup record, the mods stay preselected.
        assert_eq!(app.sapp_recovery.as_ref().unwrap().path, file);
        assert!(!app.rechecking() && app.recheck.is_none());
    }
}

/// Keeping a foreign AF model would copy bytes that no checksum proves.
#[test]
fn an_erased_file_does_not_offer_to_keep_its_af_model() {
    let work = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    let path = work.path().join("modded.eg.bin");
    write_eg(&path);
    app.set_recovery_mode(false);
    app.usb_step = UsbStep::Write;
    app.sapp_stock_eg_path = path.display().to_string();
    let shows = |app: &mut RepackerApp, label: &str| {
        let mut frame = eframe::Frame::_new_kittest();
        let mut found = false;
        for _ in 0..3 {
            app.sapp_last_port_scan = Instant::now();
            let screen = egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 1600.));
            let input = egui::RawInput { screen_rect: Some(screen), ..Default::default() };
            let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
            found = output.shapes.iter().any(|s| matches!(&s.shape,
                egui::Shape::Text(text) if text.galley.text().contains(label)));
        }
        found
    };
    app.folder_chosen = true;
    app.agreed = true;
    for erased in [false, true] {
        if erased {
            let mut eg = fs::read(&path).unwrap();
            eg[EG_PAYLOAD_SIZE..].fill(0xFF);
            fs::write(&path, eg).unwrap();
        }
        assert_eq!(crate::sapp_guard::checksum_erased(&path), erased);
        app.unusable_eg = None;
        app.unknown_models = vec!["Bird (PCNNP 744)".into()];
        app.keep_unknown_models = true;
        assert_eq!(shows(&mut app, "Do not touch it"), !erased, "chip");
        assert_eq!(shows(&mut app, "so nobody knows whether its AF model is complete"), erased);
        assert_eq!(app.keep_unknown_models, !erased);
        app.unusable_eg = Some((path.clone(), crate::sapp_guard::MODEL_LOST));
        assert_eq!(shows(&mut app, "Do not touch it"), !erased, "dialog");
        assert_eq!(shows(&mut app, "so nobody knows whether its AF model is complete"), erased);
    }
}

#[test]
fn a_drive_is_only_used_after_the_second_confirmation() {
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    for kind in [
        zf_repacker_core::sd::DriveKind::SdCard,
        zf_repacker_core::sd::DriveKind::ExternalSsd,
    ] {
        let volume = DetectedVolume {
            name: "Card".into(),
            drive_name: "Reader".into(),
            capacity_bytes: 1,
            capacity_display: "1 GB".into(),
            drive_type: kind,
            protocol: "USB".into(),
            path: temp.path().into(),
            is_nikon_hint: true,
            mount_id: None,
        };
        let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![volume], vec![]);
        // Even a single, obvious card is never chosen by the app.
        assert!(app.selected_sd_volume().is_none() && !app.can_stage());
        app.ask_drive(temp.path());
        assert!(app.drive_ask.is_some() && !app.can_stage());
        // A drive that cannot be recognized again is not accepted.
        app.confirm_drive();
        assert!(app.drive_ask.is_none() && !app.can_stage());
        // A drive that is gone after a refresh is not kept.
        app.mod_stage_sd_target = temp.path().display().to_string();
        app.refresh_sd_volumes();
        finish_scans(&mut app, &cc.egui_ctx);
        assert!(app.mod_stage_sd_target.is_empty());
    }
}

#[test]
fn choosing_the_same_folder_again_keeps_the_backup() {
    let root = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let mut app = setup(&egui::Context::default(), root.path(), "en-US");
    unlock(&mut app, root.path());
    app.set_backup_folder(root.path());
    assert!(app.sapp_verified && app.sapp_backup.is_some(), "{:?}", app.status_hint);
    let other = root.path().join("other");
    fs::create_dir(&other).unwrap();
    app.set_backup_folder(&other);
    assert!(!app.sapp_verified && app.sapp_backup.is_none(), "{:?}", app.status_hint);
}

#[test]
fn everything_is_saved_in_the_chosen_folder() {
    let temp = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
    app.folder_chosen = false;
    // Nothing is saved before a folder is chosen.
    app.mark_prefs_changed();
    app.flush_prefs();
    assert!(app.status_hint.is_none());
    app.open_folder(&ctx, Path::new("/"));
    assert!(app.folder_error.is_some() && !app.folder_chosen);
    app.dark_mode = true;
    app.open_folder(&ctx, temp.path());
    assert!(app.folder_chosen && app.folder_error.is_none() && app.dark_mode);
    app.flush_prefs();
    assert!(temp.path().join(crate::prefs::SETTINGS_FILE).is_file());
    assert_eq!(app.resolved_output_parent(), temp.path().join("builds"));
    // The next start reads the same settings again.
    app.sapp_eg_version = "03.01.02".into();
    app.mark_prefs_changed();
    app.flush_prefs();
    let mut next = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
    next.open_folder(&ctx, temp.path());
    assert!(!next.unfinished_write);
    // A force quit during a write is explained at the next start, until it is resolved.
    fs::write(next.write_marker(), "x").unwrap();
    next.open_folder(&ctx, temp.path());
    assert!(next.unfinished_write);
    next.forget_unfinished_write();
    assert!(!next.unfinished_write && !next.write_marker().exists());
    assert!(next.dark_mode && next.sapp_eg_version == "03.01.02");
}

#[test]
fn recovery_review_cancel_and_port_changes_disarm_in_all_languages() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("camera-eg.bin");
    fs::write(&path, b"fixture").unwrap();
    for lang in ["en-US", "ja-JP", "zh-CN", "zh-TW"] {
        let ctx = egui::Context::default();
        let mut app = setup(&ctx, dir.path(), lang);
        app.sapp_probed_tty = Some("test-only".into());
        unlock(&mut app, dir.path());
        app.sapp_recovery = Some(EgSource {
            path: path.clone(),
            expected: None,
            capture: None,
        });
        app.recovery_record = Some(path.clone());
        let (_tx, rx) = mpsc::channel();
        let mut job = SappBackgroundJob::new(SappJobKind::PreflightFlash, rx);
        job.running = false;
        job.last_success = Some(true);
        job.round1_passed = true;
        job.checked = Some(CheckedWrite {
            build_check: None,
            unknown_models: vec![],
            target: EgSource {
                path: path.clone(),
                expected: Some("a".repeat(64)),
                capture: None,
            },
            version: "03.01.02".into(),
            units: 13,
            snor_units: None,
            trailer: crate::sapp_guard::Trailer::Missing,
        });
        app.sapp_job = Some(job);
        app.sapp_preflight = app.flash_plan();
        assert!(app.checked_write().is_some());
        // Without a record of a camera, a modded file is no recovery.
        let record = app.recovery_record.take();
        assert!(app.flash_plan().is_none() && app.checked_write().is_none());
        app.recovery_record = record;
        let mut frame = eframe::Frame::_new_kittest();
        for (w, h, last, works) in [
            (1024., 720., false, false),
            (1024., 720., true, false),
            (1024., 720., true, true),
            (1280., 900., false, false),
            (1280., 900., true, false),
            (1280., 900., true, true),
        ] {
            app.open_review(Review::Write);
            app.sapp_confirmed = true;
            app.sapp_final = last;
            app.image_works = (works, works);
            if last && !works {
                // Without this answer nothing is written, and the question stays open.
                app.confirm_sapp_review(&ctx);
                assert!(app.sapp_review.is_some() && app.sapp_preflight.is_some() && !app.is_sapp_running());
            }
            let screen = egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(w, h));
            for i in 0..3 {
                let mut input = egui::RawInput {
                    screen_rect: Some(screen),
                    ..Default::default()
                };
                if i == 2 {
                    input.events.push(egui::Event::Key {
                        key: egui::Key::Escape,
                        physical_key: None,
                        pressed: true,
                        repeat: false,
                        modifiers: egui::Modifiers::NONE,
                    });
                }
                app.sapp_last_port_scan = Instant::now();
                let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
                if i == 1 {
                    for label in if last && !works {
                        ["Choose another backup", "Yes, it works"]
                    } else if last {
                        ["Go back", "Restore to camera now"]
                    } else {
                        ["Cancel", "Continue"]
                    } {
                        assert!(output.shapes.iter().any(|s| matches!(&s.shape,egui::Shape::Text(text) if text.galley.text()==t(label) && screen.contains_rect(text.visual_bounding_rect()))),"{lang} {w} {label}");
                    }
                }
            }
            assert!(app.sapp_review.is_none() && !app.sapp_confirmed && !app.is_sapp_running());
        }
        app.sapp_tty_override = "other".into();
        assert!(app.checked_write().is_none());
        app.sapp_tty_override.clear();
        app.sapp_detected_ports = vec!["A".into(), "B".into()];
        assert!(app.selected_tty().is_none());
    }
}

#[test]
fn install_plan_is_bound_to_bank_choices_and_cannot_survive_navigation() {
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    let path = temp.path().join("input.eg.bin");
    fs::write(&path, b"fixture").unwrap();
    app.sapp_probed_tty = Some("test-only".into());
    app.sapp_recovery_mode = false;
    assert!(app.flash_plan().is_none());
    unlock(&mut app, temp.path());
    assert!(app.flash_plan().is_none());
    app.sapp_images.push(EgSource {
        path: path.clone(),
        expected: Some(STOCK_EG_SHA256.into()),
        capture: None,
    });
    let plan = app.flash_plan().unwrap();
    assert!(plan.build.is_some());
    let (_tx, rx) = mpsc::channel();
    let mut job = SappBackgroundJob::new(SappJobKind::PreflightFlash, rx);
    job.running = false;
    job.last_success = Some(true);
    job.checked = Some(CheckedWrite {
        build_check: None,
        unknown_models: vec![],
        target: EgSource {
            path,
            expected: Some("b".repeat(64)),
            capture: None,
        },
        version: "03.01.02".into(),
        units: 7,
        snor_units: None,
        trailer: crate::sapp_guard::Trailer::Valid,
    });
    app.sapp_preflight = Some(plan);
    app.sapp_job = Some(job);
    assert!(app.checked_write().is_none());
    app.sapp_job.as_mut().unwrap().round1_passed = true;
    assert!(app.checked_write().is_some());
    app.selected_optional_banks.insert("changed".into());
    assert!(app.checked_write().is_none());
    app.sapp_review = Some(Review::Write);
    app.sapp_confirmed = true;
    app.set_tab(ActiveTab::AfModels);
    assert!(!app.sapp_confirmed && app.sapp_review.is_none() && app.sapp_preflight.is_none());
}

#[test]
fn staging_rejects_changed_destinations_and_non_files() {
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    confirm(&mut app, Review::Stage(temp.path().into()));
    app.confirm_sapp_review(&ctx);
    assert!(app.sapp_job.is_none() && !app.sapp_confirmed);
    assert!(RepackerApp::can_copy_helper(temp.path()));
    let dest = temp.path().join("SAPPLED.BIN");
    fs::create_dir(&dest).unwrap();
    assert!(!RepackerApp::can_copy_helper(temp.path()));
    #[cfg(unix)]
    {
        fs::remove_dir(&dest).unwrap();
        std::os::unix::fs::symlink("missing", dest).unwrap();
        assert!(!RepackerApp::can_copy_helper(temp.path()));
    }
}

#[test]
#[ignore = "uses real backup inputs with a RAM-only transport"]
fn recovery_through_gui_and_python_for_archived_captures() {
    use crate::sapp_guard::Trailer;
    let root = PathBuf::from(std::env::var_os("ZF_AUDIT_BACKUPS").unwrap());
    let images = scan_backups(&root);
    for (session, trailer) in [
        ("20261220-120712", Trailer::Erased),
        ("20261221-165646", Trailer::Stale),
    ] {
        let work = tempfile::tempdir().unwrap();
        let ctx = egui::Context::default();
        let mut app = setup(&ctx, work.path(), "en-US");
        app.sapp_bundle.as_mut().unwrap().script_path = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../scripts/test-sapp-recovery.py")
            .canonicalize()
            .unwrap();
        let source = images
            .iter()
            .find(|v| v.path == root.join(format!("zf-nor-backup-{session}/eg-live-before.bin")))
            .unwrap();
        app.sapp_recovery = Some(source.clone());
        // Like the file check: this modded file was read from a camera by the app.
        app.recovery_record = source.read_from_camera().then(|| source.path.clone());
        assert!(app.recovery_record.is_some());
        seed_camera(work.path(), &source.path);
        app.start_sapp_probe(&ctx);
        finish(&mut app, &ctx);
        assert!(app.probed());
        if !app.sapp_recovery_mode {
            app.camera_works = true;
            app.start_sapp_backup(&ctx);
            finish(&mut app, &ctx);
        }
        assert!(
            app.write_unlocked(),
            "{:?}",
            app.sapp_job.as_ref().unwrap().log_lines
        );
        app.preflight(&ctx);
        finish(&mut app, &ctx);
        let checked = app
            .checked_write()
            .unwrap_or_else(|| panic!("{:?}", app.sapp_job.as_ref().unwrap().log_lines));
        assert_eq!(checked.trailer, trailer);
        assert_eq!(checked.target.expected, source.expected);
        assert_eq!(checked.units, 2); // the changed byte and the rebuilt checksum
        confirm(&mut app, Review::Write);
        app.confirm_sapp_review(&ctx);
        finish(&mut app, &ctx);
        let job = app.sapp_job.as_ref().unwrap();
        assert!(
            job.round2_passed && job.last_success == Some(true),
            "{:?}",
            job.log_lines
        );
        // The app received one log line per written block, and the bars are full.
        let blocks = job.log_lines.iter().filter(|l| l.contains("[HW VERIFIED]")).count();
        assert_eq!(blocks, 2, "{:?}", job.log_lines);
        assert!(job.stages[1].done && job.stages[2].done && job.stages[1].progress == 1.);
        assert!(!app.sapp_confirmed && app.checked_write().is_none());
        // The result is saved, but a recovery is never offered as a backup.
        let saved = fs::read_dir(work.path()).unwrap().flatten().any(|e| {
            e.file_name().to_string_lossy().starts_with("zf-recovery-")
                && e.path().join("eg-live-after.bin").is_file()
                && e.path().join("post-flash-validation-receipt.json").is_file()
        });
        assert!(saved && scan_backups(work.path()).is_empty());
    }
}

#[test]
#[ignore = "needs sessions written by the v0.5.5 helper, see ZF_V055_BACKUPS"]
fn backups_of_v055_can_be_used_for_recovery() {
    use crate::sapp_guard::SnorSource;
    use zf_repacker_core::constants::STOCK_EG_SHA256;
    let root = PathBuf::from(std::env::var_os("ZF_V055_BACKUPS").unwrap());
    let names: serde_json::Value =
        serde_json::from_slice(&fs::read(root.with_file_name("names.json")).unwrap()).unwrap();
    let file = |session: &str, name: &str| root.join(names[session].as_str().unwrap()).join(name);
    let images = scan_backups(&root);
    let listed = |path: PathBuf| images.iter().find(|s| s.path == path);
    // Nikon's original, a finished install, and the good backup before a write that broke off.
    let stock = listed(file("stock", "eg-live-before.bin")).unwrap();
    assert_eq!(stock.snapshot().unwrap().member, STOCK_EG_SHA256);
    assert_eq!(stock_image(&images).unwrap().snapshot().unwrap().member, STOCK_EG_SHA256);
    let modded = listed(file("installed", "eg-live-after.bin")).unwrap();
    assert!(modded.read_from_camera() && modded.snapshot().unwrap().rebuilt_from.is_none());
    listed(file("broken", "eg-live-before.bin")).unwrap().snapshot().unwrap();
    // Nikon's original can also be rebuilt from the modded backup.
    let original = EgSource::stock(modded.path.clone()).snapshot().unwrap();
    assert_eq!(original.member, STOCK_EG_SHA256);
    assert!(original.rebuilt_from.is_some());
    // A backup of the half-written camera is never offered.
    let half = file("half", "eg-live-before.bin");
    assert!(half.is_file() && listed(half.clone()).is_none());
    for source in [EgSource { path: half.clone(), expected: None, capture: None }, EgSource::stock(half)] {
        eprintln!("half-written: {:?}", source.snapshot().map(|s| s.member));
    }
    for name in ["snor-user-0x05980000.bin", "nor-full-128m.bin"] {
        SnorSource::read(&file("stock", name)).unwrap();
    }
}

#[test]
fn stock_picker_overrides_discovery_and_invalidates_review() {
    let work = tempfile::tempdir().unwrap();
    let path = work.path().join("stock-eg-payload.bin");
    fs::File::create(&path)
        .unwrap()
        .set_len(EG_PAYLOAD_SIZE as u64)
        .unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    app.sapp_recovery_mode = false;
    app.sapp_probed_tty = Some("test-only".into());
    assert!(app.flash_plan().is_none(), "no write without a backup");
    unlock(&mut app, work.path());
    let plan = app.flash_plan().unwrap();
    assert_eq!(plan.source.path, path);
    assert_eq!(plan.source.expected.as_deref(), Some(STOCK_EG_SHA256));
    app.sapp_preflight = Some(plan);
    app.sapp_review = Some(Review::Write);
    app.sapp_confirmed = true;
    let external = work.path().join("external NOR.bin");
    app.select_stock_source(Some(&external));
    assert!(app.flash_plan().is_none()); // Missing explicit file must never fall back.
    assert!(app.sapp_preflight.is_none() && app.sapp_review.is_none() && !app.sapp_confirmed);
    fs::write(&external, b"wrong size").unwrap();
    let chosen = app.flash_plan().unwrap().source;
    assert_eq!(chosen.path, external);
    assert!(chosen.snapshot().is_err());
    app.select_stock_source(None);
    assert_eq!(app.flash_plan().unwrap().source.path, path);
}

#[test]
#[ignore = "set ZF_STOCK_EG and ZF_TEST_CLI for offline packaged build parity"]
fn gui_script_and_packaged_cli_build_parity() {
    let stock = PathBuf::from(std::env::var_os("ZF_STOCK_EG").unwrap());
    let cli = PathBuf::from(std::env::var_os("ZF_TEST_CLI").unwrap());
    let meta: serde_json::Value =
        serde_json::from_str(include_str!("../../../../embedded/library-meta.json")).unwrap();
    for version in ["03.01.00", "03.01.02", "minimum", "custom-af", "wifi"] {
        let work = tempfile::tempdir().unwrap();
        let ctx = egui::Context::default();
        let mut app = setup(&ctx, work.path(), "en-US");
        assert_eq!(app.mod_target_version, "03.01.02");
        assert_eq!(app.sapp_eg_version, "03.01.00");
        app.sapp_recovery_mode = false;
        app.select_stock_source(Some(&stock));
        if version == "minimum" {
            app.selected_optional_banks.clear();
            app.af_selection = AfModelSelection::all_stock();
        } else if version == "custom-af" {
            app.set_af_slot_variant("bird", "stock");
        } else if version == "wifi" {
            app.wifi_region_on = true;
            app.wifi_region = "14-16".into();
        } else {
            app.sapp_eg_version = version.into();
        }
        let bundle = app.sapp_bundle.as_mut().unwrap();
        bundle.script_path = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../scripts/test-sapp-recovery.py")
            .canonicalize()
            .unwrap();
        if let Some(python) = std::env::var_os("ZF_TEST_PYTHON") {
            bundle.python_bin = python.into();
        }
        bundle.repacker_cli_path = cli.clone();
        seed_camera(work.path(), &stock);
        app.start_sapp_probe(&ctx);
        finish(&mut app, &ctx);
        assert!(app.probed());
        if !app.sapp_recovery_mode {
            app.camera_works = true;
            app.start_sapp_backup(&ctx);
            finish(&mut app, &ctx);
        }
        assert!(
            app.write_unlocked(),
            "{:?}",
            app.sapp_job.as_ref().unwrap().log_lines
        );
        app.preflight(&ctx);
        finish(&mut app, &ctx);
        let checked = app
            .checked_write()
            .unwrap_or_else(|| panic!("{:?}", app.sapp_job.as_ref().unwrap().log_lines));
        let built = checked.target.snapshot().unwrap();
        assert_eq!(built.version, app.sapp_eg_version);
        if matches!(version, "minimum" | "custom-af" | "wifi") {
            assert_ne!(built.member, meta["versions"]["03.01.00"]["eg_sha256"]);
        } else {
            assert_eq!(built.member, meta["versions"][version]["eg_sha256"]);
        }
        // A builder that writes another region than the one on the screen is refused.
        if version == "wifi" {
            let wrong = wrong_region_builder(work.path(), &cli);
            for (tool, accepted) in [(&wrong, false), (&cli, true)] {
                app.sapp_bundle.as_mut().unwrap().repacker_cli_path = tool.clone();
                // The simulated camera only lets this program build.
                std::env::set_var("ZF_TEST_CLI", tool);
                app.preflight(&ctx);
                finish(&mut app, &ctx);
                let log = &app.sapp_job.as_ref().unwrap().log_lines;
                assert_eq!(app.checked_write().is_some(), accepted, "{log:?}");
                assert_eq!(log.iter().any(|l| l.contains("Incomplete preflight")), !accepted, "{log:?}");
            }
        }
    }
}

/// A program that passes everything on to the real builder, but swaps the Wi-Fi region.
#[cfg(unix)]
fn wrong_region_builder(folder: &Path, cli: &Path) -> PathBuf {
    use std::os::unix::fs::PermissionsExt;
    let wrong = folder.join("wrong-region");
    let script = format!(
        "#!/bin/sh\nn=$#\nwhile [ $n -gt 0 ]; do a=$1; shift; [ \"$a\" = 14-16 ] && a=4-6; set -- \"$@\" \"$a\"; n=$((n-1)); done\nexec '{}' \"$@\"\n",
        cli.display()
    );
    fs::write(&wrong, script).unwrap();
    fs::set_permissions(&wrong, fs::Permissions::from_mode(0o755)).unwrap();
    wrong
}

/// Windows starts no scripts this way, so the same stand-in is compiled.
#[cfg(windows)]
fn wrong_region_builder(folder: &Path, cli: &Path) -> PathBuf {
    let source = folder.join("wrong-region.rs");
    let wrong = folder.join("wrong-region.exe");
    let code = format!(
        "fn main() {{ let args = std::env::args().skip(1).map(|a| if a == \"14-16\" {{ \"4-6\".into() }} else {{ a }}); \
         std::process::exit(std::process::Command::new({:?}).args(args).status().unwrap().code().unwrap()) }}",
        cli.display().to_string()
    );
    fs::write(&source, code).unwrap();
    let rustc = std::env::var_os("RUSTC").unwrap_or_else(|| "rustc".into());
    assert!(std::process::Command::new(rustc).arg("-o").args([&wrong, &source]).status().unwrap().success());
    wrong
}

#[test]
fn preflight_and_flash_buttons_stay_visible_including_when_already_matching() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("stock-eg.bin");
    fs::write(&path, b"fixture").unwrap();
    for lang in ["en-US", "ja-JP", "zh-CN", "zh-TW"] {
        let ctx = egui::Context::default();
        let mut app = setup(&ctx, dir.path(), lang);
        app.sapp_recovery_mode = false;
        let mut frame = eframe::Frame::_new_kittest();
        let screen = egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.));
        let mut has_labels = |app: &mut RepackerApp, labels: &[&'static str]| {
            app.sapp_last_port_scan = Instant::now();
            let output = ctx.run(
                egui::RawInput {
                    screen_rect: Some(screen),
                    ..Default::default()
                },
                |ctx| app.update(ctx, &mut frame),
            );
            for &label in labels {
                assert!(
                    output.shapes.iter().any(|s| matches!(
                        &s.shape,
                        egui::Shape::Text(text)
                            if text.galley.text() == t(label)
                                && screen.contains_rect(text.visual_bounding_rect())
                    )),
                    "{lang} missing {label}"
                );
            }
        };
        // 1. Before the connection check
        has_labels(&mut app, &["Connect again"]);
        unlock(&mut app, dir.path());
        // 2. Probed with stock image, before preflight
        app.sapp_probed_tty = Some("test-only".into());
        app.sapp_images.push(EgSource {
            path: path.clone(),
            expected: Some(STOCK_EG_SHA256.into()),
            capture: None,
        });
        has_labels(&mut app, &["Check without writing", "Write to camera…"]);
        // 3. Preflight passed with 0 changed units (camera already matches target)
        let (_tx, rx) = mpsc::channel();
        let mut job = SappBackgroundJob::new(SappJobKind::PreflightFlash, rx);
        job.running = false;
        job.last_success = Some(true);
        job.round1_passed = true;
        job.checked = Some(CheckedWrite {
            build_check: None,
            unknown_models: vec![],
            target: EgSource {
                path: path.clone(),
                expected: Some("c".repeat(64)),
                capture: None,
            },
            version: "03.01.00".into(),
            units: 0,
            snor_units: None,
            trailer: crate::sapp_guard::Trailer::Valid,
        });
        app.sapp_preflight = app.flash_plan();
        app.sapp_job = Some(job);
        assert!(app.checked_write().is_some());
        has_labels(&mut app, &["Check again", "Write to camera…"]);
        // Review modal also stays valid & confirmable when units == 0 (Modal settles on frame 2)
        app.sapp_review = Some(Review::Write);
        app.sapp_confirmed = true;
        let mut output = egui::FullOutput::default();
        for _ in 0..2 {
            app.sapp_last_port_scan = Instant::now();
            output = ctx.run(
                egui::RawInput {
                    screen_rect: Some(screen),
                    ..Default::default()
                },
                |ctx| app.update(ctx, &mut frame),
            );
        }
        assert!(
            output.shapes.iter().any(|s| matches!(
                &s.shape,
                egui::Shape::Text(text)
                    if text.galley.text() == t("Continue")
                        && screen.contains_rect(text.visual_bounding_rect())
            )),
            "{lang} missing Write EG now when units == 0"
        );
    }
}

#[test]
fn a_modded_backup_is_the_starting_file_when_there_is_no_original() {
    let work = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    app.sapp_recovery_mode = false;
    app.sapp_probed_tty = Some("test-only".into());
    unlock(&mut app, work.path());
    let dir = app.sapp_backup.as_ref().unwrap().dir.clone();
    let backup = app.sapp_backup.as_mut().unwrap();
    backup.stock = false;
    backup.version = Some("03.01.02".into());
    fs::create_dir_all(&dir).unwrap();
    fs::write(dir.join("eg-live-before.bin"), b"fixture").unwrap();
    app.sapp_images.clear();
    let source = app.flash_plan().unwrap().source;
    assert_eq!(source, EgSource::stock(dir.join("eg-live-before.bin")));
    assert!(app.starts_from_modded_backup());
    // Another firmware than C 3.01 can never be a starting file.
    app.sapp_backup.as_mut().unwrap().version = Some("03.00.00".into());
    assert!(app.stock_source().is_none());
}

#[test]
fn a_file_without_a_way_back_to_the_original_asks_for_it() {
    let work = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    app.sapp_recovery_mode = false;
    let path = work.path().join("other.eg.bin");
    let mut eg = vec![0x5A; EG_PAYLOAD_SIZE];
    for at in [0x14E_AA8C, 0x4A9_A5B2, 0x4B7_A588] {
        eg[at..at + 12].copy_from_slice(b"Ver.03.01.00");
    }
    let crc = zf_repacker_core::crypto::crc16_xmodem(&eg);
    // A wrong checksum means damage, a correct one means mods that change too much.
    for (trailer, expected) in [(crc ^ 1, DAMAGED), (crc, NOT_REBUILT)] {
        eg.truncate(EG_PAYLOAD_SIZE);
        eg.extend_from_slice(&trailer.to_be_bytes());
        fs::write(&path, &eg).unwrap();
        app.unusable_eg = None;
        app.pick_eg(&path);
        assert_eq!(app.unusable_eg, Some((path.clone(), expected)));
        assert!(app.stock_source().is_none_or(|s| s.path != path), "it must not be accepted");
    }
    assert!(app.dialog_open());
    // The same bytes with the app's own record are what a camera holds after its own full write:
    // not damaged. Here only the way back to the original is missing.
    let eg = {
        eg.truncate(EG_PAYLOAD_SIZE);
        eg.extend_from_slice(&(crc ^ 1).to_be_bytes());
        &eg
    };
    let session = work.path().join("zf-nor-backup-20261223-040859");
    fs::create_dir(&session).unwrap();
    let path = session.join("eg-live-before.bin");
    fs::write(&path, eg).unwrap();
    let full = zf_repacker_core::crypto::sha256_hex(eg);
    let payload = zf_repacker_core::crypto::sha256_hex(&eg[..EG_PAYLOAD_SIZE]);
    fs::write(
        session.join("backup-receipt.json"),
        serde_json::json!({"passed": true, "validation_round1": {"passed": true, "eg_crc16_ok": false,
            "eg_full_sha256": full, "eg_payload_sha256": payload}}).to_string(),
    )
    .unwrap();
    app.unusable_eg = None;
    app.pick_eg(&path);
    assert_eq!(app.unusable_eg, Some((path, NOT_REBUILT)));
}

/// Without its checksum nobody knows whether these bytes are whole. They never go back as they are.
#[test]
fn an_erased_checksum_leads_to_the_original_only() {
    let work = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    let session = work.path().join("zf-nor-backup-20261223-040859");
    fs::create_dir(&session).unwrap();
    let real = std::env::var_os("ZF_TEST_MODDED").map(|path| fs::read(path).unwrap());
    let unknown = real.is_none();
    let mut eg = real.unwrap_or_else(|| {
        write_eg(&session.join("eg-live-before.bin"));
        fs::read(session.join("eg-live-before.bin")).unwrap()
    });
    assert_eq!(eg.len(), zf_repacker_core::constants::EG_SIZE_WITH_CRC);
    let crc = [eg[EG_PAYLOAD_SIZE], eg[EG_PAYLOAD_SIZE + 1]];
    let path = session.join("eg-live-before.bin");
    for trailer in [[0xFF; 2], [crc[0] ^ 1, crc[1]]] {
        eg.truncate(EG_PAYLOAD_SIZE);
        eg.extend_from_slice(&trailer);
        fs::write(&path, &eg).unwrap();
        fs::write(
            session.join("backup-receipt.json"),
            serde_json::json!({"passed": true, "validation_round1": {"passed": true, "eg_crc16_ok": false,
                "eg_full_sha256": zf_repacker_core::crypto::sha256_hex(&eg),
                "eg_payload_sha256": zf_repacker_core::crypto::sha256_hex(&eg[..EG_PAYLOAD_SIZE])}}).to_string(),
        )
        .unwrap();
        app.refresh_sapp_backup_status();
        app.unusable_eg = None;
        app.pick_eg(&path);
        let erased = trailer == [0xFF; 2];
        assert_eq!(app.sapp_images.iter().any(|s| s.path == path), erased);
        if !erased {
            // Wrong, but not erased: refused as before.
            let (ok, text) = app.sapp_pick.clone().unwrap();
            assert!(!ok && text.contains("Recovery blocked") && app.sapp_recovery.is_none(), "{text}");
        } else if unknown {
            // The app tried to rebuild the original, which this example does not hold.
            assert_eq!(app.unusable_eg, Some((path.clone(), NOT_REBUILT)));
            assert!(app.sapp_recovery.is_none());
        } else {
            assert!(app.sapp_pick.as_ref().unwrap().0 && app.recovery_modded && app.recovery_erased);
            // As the start of an installation too, no checksum is claimed for this file.
            app.set_recovery_mode(false);
            app.pick_eg(&path);
            let (ok, text) = app.sapp_pick.clone().unwrap();
            assert!(ok && !text.contains("checksum") && text.contains("was rebuilt"), "{text}");
            app.set_recovery_mode(true);
            app.pick_eg(&path);
            for original in [true, false] {
                app.recover_original(original);
                let source = app.sapp_recovery.clone().unwrap();
                assert_eq!(source, EgSource::stock(path.clone()));
                assert_eq!(source.snapshot().unwrap().member, STOCK_EG_SHA256);
            }
        }
    }
    // A file that differs from its receipt stays refused.
    eg.truncate(EG_PAYLOAD_SIZE);
    eg.extend_from_slice(&[0xFF; 2]);
    fs::write(&path, &eg).unwrap();
    app.pick_eg(&path);
    let (ok, text) = app.sapp_pick.clone().unwrap();
    assert!(!ok && text.contains("differs from the receipt") && app.sapp_recovery.is_none(), "{text}");
}

/// Both recovery choices for a real modded file, and the same file as the start of an installation.
#[test]
#[ignore = "set ZF_TEST_MODDED to one real modded EG or NOR backup with its camera receipt beside it"]
fn a_real_modded_file_can_start_or_restore() {
    let modded = PathBuf::from(std::env::var_os("ZF_TEST_MODDED").unwrap());
    let work = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    app.sapp_recovery_mode = false;
    app.pick_eg(&modded);
    let (ok, text) = app.sapp_pick.clone().unwrap();
    assert!(ok && text.contains("rebuilt from it"), "{text}");
    assert!(app.unusable_eg.is_none());
    let copy = app.stock_source().unwrap().snapshot().unwrap();
    assert_eq!(copy.member, STOCK_EG_SHA256);

    app.sapp_recovery_mode = true;
    app.pick_eg(&modded);
    assert!(app.recovery_modded);
    let as_it_is = app.sapp_recovery.as_ref().unwrap().snapshot().unwrap();
    assert_ne!(as_it_is.member, STOCK_EG_SHA256);
    app.recover_original(true);
    assert!(app.recovery_modded, "the choice stays visible");
    let original = app.sapp_recovery.as_ref().unwrap().snapshot().unwrap();
    assert_eq!((original.member.as_str(), original.version.as_str()), (STOCK_EG_SHA256, "03.01.00"));
    app.recover_original(false);
    assert_eq!(app.sapp_recovery.as_ref().unwrap().snapshot().unwrap().member, as_it_is.member);
}

/// A foreign AF model never stops the work: the user can overwrite it, keep it, or go back to Nikon's.
#[test]
#[ignore = "set ZF_TEST_UNKNOWN_AF to a modded EG with an AF model that is not from zf-mods"]
fn a_foreign_af_model_warns_and_the_user_decides() {
    let modded = PathBuf::from(std::env::var_os("ZF_TEST_UNKNOWN_AF").unwrap());
    let work = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, work.path(), "en-US");
    app.sapp_recovery_mode = false;
    app.pick_eg(&modded);
    assert!(app.sapp_pick.as_ref().unwrap().0 && app.unusable_eg.is_none());
    assert_eq!(app.unknown_models(), ["Bird (PCNNP 744)"]);
    assert!(!app.keep_unknown_models, "overwriting is preselected");
    let copy = app.stock_source().unwrap().snapshot().unwrap();
    assert_eq!(copy.member, STOCK_EG_SHA256);
    assert_eq!(fs::read(copy.build_source()).unwrap(), fs::read(&modded).unwrap());
    app.choose_unknown_models(true);
    assert!(app.keep_unknown_models);
    assert_eq!(app.unknown_models(), ["Bird (PCNNP 744)"], "the choice stays visible");

    app.sapp_recovery_mode = true;
    app.pick_eg(&modded);
    app.recover_original(true);
    assert!(app.unusable_eg.is_none());
    assert_eq!(app.sapp_recovery.as_ref().unwrap().snapshot().unwrap().member, STOCK_EG_SHA256);
}

#[test]
fn the_sd_card_way_recommends_a_backup_once_and_never_forces_it() {
    let dir = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, dir.path(), "en-US");
    app.open_sd_build();
    assert!(app.tab == ActiveTab::BuildEg && app.sd_backup_ask);
    assert_eq!(app.top_steps().iter().map(|s| s.label).collect::<Vec<_>>(), ["Select Mods", "AF Models", "Build FW"]);
    // Without a camera, the way to step 4 starts at step 3 and says so.
    app.usb_step = UsbStep::Card;
    app.go_to_backup();
    assert!(app.tab == ActiveTab::SappFlash && !app.sd_backup_ask);
    assert!(app.usb_step == UsbStep::Card && app.status_hint.is_some());
    app.open_sd_build();
    assert!(!app.sd_backup_ask, "asked only once");
    // With a connected camera, it opens step 4 at once.
    app.sapp_probed_tty = Some("test-only".into());
    app.set_tab(ActiveTab::BuildEg);
    app.go_to_backup();
    assert!(app.tab == ActiveTab::SappFlash && app.usb_step == UsbStep::Backup);
}

#[test]
fn the_gpt_window_works_from_every_page() {
    let dir = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    for tab in [ActiveTab::ModStudio, ActiveTab::BuildEg, ActiveTab::SappFlash] {
        let mut app = setup(&ctx, dir.path(), "en-US");
        app.set_tab(tab);
        app.gpt_open = true;
        // No such card: the last button must answer, and nothing may be erased.
        app.open_review(Review::Format(dir.path().join("gone"), CardFormat::Gpt));
        app.sapp_confirmed = true;
        app.sapp_final = true;
        app.confirm_sapp_review(&ctx);
        assert!(app.sapp_review.is_none() && app.card_format.is_none(), "{tab:?}");
        assert!(app.status_hint.as_ref().is_some_and(|(ok, _)| !ok), "{tab:?}");
    }
}

/// A refused write changed nothing. It must not look like a broken one, and it
/// must not hide an earlier write that is still broken.
#[test]
fn a_refused_write_is_not_a_broken_write() {
    // Long USB errors are shortened, the last line must survive.
    let refused = &format!("error: The backup differs from the camera. {}", "x".repeat(700));
    let nothing = crate::sapp_runner::NOTHING_WRITTEN;
    for (lines, earlier) in [
        (vec![refused.as_str(), nothing], false),
        (vec![refused.as_str(), nothing], true),
        (vec!["error: USB lost", "The camera now holds a mix of old and new firmware."], false),
    ] {
        let broken = !lines.contains(&nothing);
        let temp = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
        let ctx = egui::Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
        app.open_folder(&ctx, temp.path());
        fs::write(app.write_marker(), "x").unwrap();
        app.earlier_write = earlier.then_some(Note { settings: None, older: Some("20261223-101500".into()), boot: false });
        app.sapp_verified = true;
        app.usb_step = UsbStep::Write;
        let (tx, rx) = mpsc::channel();
        app.sapp_job = Some(SappBackgroundJob::new(SappJobKind::ApplyFlash, rx));
        for line in lines {
            tx.send(crate::sapp_runner::SappJobEvent::Line(format!("[stderr] {line}"))).unwrap();
        }
        tx.send(crate::sapp_runner::SappJobEvent::Finished {
            kind: SappJobKind::ApplyFlash,
            success: false,
            exit_code: 1,
        })
        .unwrap();
        finish(&mut app, &ctx);
        assert_eq!(app.write_failed(), broken);
        assert_eq!(app.write_marker().is_file(), broken || earlier);
        assert!(!app.sapp_verified, "the camera must be compared again");
        assert_eq!(app.usb_step == UsbStep::Verify, !broken);
    }
}


/// USB broke off in the final comparison: a new check is offered, and it closes the case.
#[test]
fn a_complete_write_can_be_checked_again() {
    let temp = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let mut app = RepackerApp::from_prefs(&cc, UserPrefs::default(), vec![], vec![]);
    app.open_folder(&ctx, temp.path());
    let source = EgSource {
        path: temp.path().join("target.eg.bin"),
        expected: Some("a".repeat(64)),
        capture: None,
    };
    fs::write(&source.path, "x").unwrap();
    fs::write(app.write_marker(), "x").unwrap();
    let plan = FlashPlan {
        source: source.clone(),
        tty: "test-only".into(),
        snor: None,
        build: None,
        folder: temp.path().into(),
        backup: None,
        keep_unknown_models: false,
        record: None,
    };
    let other_area = format!("error: {OTHER_AREA}");
    for (line, rest, again) in [
        ("The camera now holds a mix of old and new firmware.", true, false),
        ("error: The final check found a difference. Do not start the camera normally.", true, true),
        // Only the firmware could be compared again.
        ("error: The final check found a difference. Do not start the camera normally.", false, false),
        ("All units were written, but the final check could not be completed.", false, false),
        (other_area.as_str(), true, false),
        ("All units were written, but the final check could not be completed.", true, true),
    ] {
        app.sapp_writing = Some(plan.clone());
        let (tx, rx) = mpsc::channel();
        app.sapp_job = Some(SappBackgroundJob::new(SappJobKind::ApplyFlash, rx));
        let differs = line.starts_with("error:");
        let long = "x".repeat(700);
        let usb = format!("error: {long}");
        if rest {
            tx.send(crate::sapp_runner::SappJobEvent::Line("[AFTER WRITE] boot=1 snor=2".into())).unwrap();
        }
        for line in if differs { [line, long.as_str()] } else { [usb.as_str(), line] } {
            tx.send(crate::sapp_runner::SappJobEvent::Line(format!("[stderr] {line}"))).unwrap();
        }
        tx.send(crate::sapp_runner::SappJobEvent::Finished {
            kind: SappJobKind::ApplyFlash,
            success: false,
            exit_code: 1,
        })
        .unwrap();
        finish(&mut app, &ctx);
        assert!(app.write_failed() && app.write_marker().is_file());
        assert_eq!(app.recheck.is_some(), again, "{line}");
        assert_eq!(app.sapp_job.as_ref().unwrap().final_difference(), differs);
    }
    app.start_recheck();
    assert!(app.sapp_recovery_mode && app.sapp_job.is_none());
    assert_eq!(app.sapp_recovery, Some(source));
    assert!(app.write_marker().is_file(), "only a passed check closes the case");
}

#[test]
fn a_failed_format_names_the_right_layout_to_finish_by_hand() {
    let sapp = format_failed(CardFormat::Sapp, "The disk is busy.");
    assert!(sapp.contains("The disk is busy. Read") && sapp.contains("Master Boot Record"), "{sapp}");
    let gpt = format_failed(CardFormat::Gpt, "");
    assert!(gpt.contains("GUID Partition Map") && !gpt.contains("Master Boot Record"), "{gpt}");
}

/// Drawing must leave the processor to the USB reader, also without a graphics card.
#[test]
fn a_transfer_draws_few_pictures_but_keeps_moving() {
    few_pictures(SappJobKind::BackupOnly);
}

// The moving bar of this short job once took a whole core, and the check itself got none.
#[test]
fn the_connection_check_draws_few_pictures() {
    few_pictures(SappJobKind::Probe);
}

fn few_pictures(kind: SappJobKind) {
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    app.reduce_motion = false;
    app.agreed = true;
    app.folder_chosen = true;
    app.sapp_recovery_mode = false;
    if kind.moves_data() {
        app.usb_step = UsbStep::Backup;
    }
    // 30 progress lines and 10 log lines a second, until the test has seen enough.
    let enough = temp.path().join("enough");
    let script = temp.path().join("fake.py");
    fs::write(
        &script,
        "import os, sys, time\n\
         for n in range(1, 901):\n    \
             if os.path.exists(sys.argv[1]): break\n    \
             print(f'[PROGRESS phase=backup done={n} total=1000 detail=bytes]', file=sys.stderr, flush=True)\n    \
             if n % 3 == 0: print('line', n, flush=True)\n    \
             time.sleep(1 / 30)\n",
    )
    .unwrap();
    let (wake, woken) = mpsc::channel();
    ctx.set_request_repaint_callback(move |info| {
        let _ = wake.send(Instant::now() + info.delay);
    });
    app.sapp_job = Some(SappBackgroundJob::spawn(
        ctx.clone(),
        kind,
        app.sapp_bundle.as_ref().unwrap().python_bin.clone(),
        vec![script.display().to_string(), enough.display().to_string()],
        temp.path().into(),
        None,
    ));
    let mut frame = eframe::Frame::_new_kittest();
    let started = Instant::now();
    let mut due = started;
    let mut seen = Vec::new();
    // Like the window: draw when a picture is due, at most 60 times a second.
    while app.is_sapp_running() {
        assert!(started.elapsed() < Duration::from_secs(60), "the job does not end");
        while let Ok(at) = woken.recv_timeout(due.saturating_duration_since(Instant::now())) {
            due = due.min(at);
        }
        due = Instant::now() + Duration::from_secs(60);
        app.sapp_last_port_scan = Instant::now();
        let input = egui::RawInput {
            screen_rect: Some(egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.))),
            time: Some(started.elapsed().as_secs_f64()),
            ..Default::default()
        };
        let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
        // What is on the screen, not what the job knows.
        let bar = super::layout_tests::meter_fractions(&output, 10.).into_iter().fold(0., f32::max);
        let line = output.shapes.iter().filter_map(|item| match &item.shape {
            egui::Shape::Text(text) if item.clip_rect.intersects(text.visual_bounding_rect()) => {
                text.galley.text().lines().filter_map(|l| l.strip_prefix("line ")?.trim().parse().ok()).max()
            }
            _ => None,
        });
        seen.push((bar, line.max().unwrap_or(0)));
        let bars = seen.windows(2).filter(|p| p[0].0 < p[1].0).count();
        let logs = seen.windows(2).filter(|p| p[0].1 < p[1].1).count();
        if started.elapsed().as_secs() >= 3 && (bars.min(logs) >= 6 || !kind.moves_data()) {
            fs::write(&enough, b"").unwrap();
        }
        std::thread::sleep(Duration::from_millis(16));
    }
    let seconds = started.elapsed().as_secs_f32();
    let steps = seen.windows(2).filter(|p| p[0].0 < p[1].0).count() as f32;
    let lines = seen.windows(2).filter(|p| p[0].1 < p[1].1).count() as f32;
    eprintln!("{} pictures in {seconds:.1} s, {steps} steps of the bar, {lines} of the log", seen.len());
    assert!(steps.min(lines) >= 6. || !kind.moves_data(), "bar {steps}, log {lines} in {seconds} s: {seen:?}");
    assert!(seen.len() as f32 <= 5. * seconds + 4., "{} pictures in {seconds} s", seen.len());
}

fn finish_scans(app: &mut RepackerApp, ctx: &egui::Context) {
    let started = Instant::now();
    while app.drive_scan.running() || app.port_scan.running() {
        assert!(started.elapsed() < Duration::from_secs(30), "a scan does not end");
        std::thread::sleep(Duration::from_millis(20));
        app.poll_workers(ctx);
    }
}

/// Stand-ins for a slow drive scan and a slow or silent port search.
#[test]
fn slow_scans_leave_the_window_the_list_and_the_choice() {
    use std::sync::atomic::{AtomicUsize, Ordering};
    static DRIVES: AtomicUsize = AtomicUsize::new(0);
    static PORTS: AtomicUsize = AtomicUsize::new(0);
    // Each stand-in runs until the test lets it go.
    static HELD: std::sync::Mutex<Vec<mpsc::Receiver<()>>> = std::sync::Mutex::new(Vec::new());
    fn held() {
        let gate = HELD.lock().unwrap().pop();
        if let Some(gate) = gate {
            let _ = gate.recv_timeout(Duration::from_secs(60));
        }
    }
    fn no_drives() -> Option<Vec<DetectedVolume>> {
        DRIVES.fetch_add(1, Ordering::SeqCst);
        held();
        Some(Vec::new())
    }
    fn no_answer() -> Option<Vec<String>> {
        PORTS.fetch_add(1, Ordering::SeqCst);
        held();
        None
    }
    let gates: Vec<_> = (0..2)
        .map(|_| {
            let (release, gate) = mpsc::channel();
            HELD.lock().unwrap().push(gate);
            release
        })
        .collect();
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    app.drive_scan.find = no_drives;
    app.port_scan.find = no_answer;
    app.sapp_detected_ports = vec!["old".into()];
    #[cfg(unix)]
    let mount_id = {
        use std::os::unix::fs::MetadataExt;
        Some(fs::metadata(temp.path()).unwrap().dev())
    };
    #[cfg(not(unix))]
    let mount_id = None;
    let card = DetectedVolume {
        name: "Card".into(),
        drive_name: String::new(),
        capacity_bytes: 1,
        capacity_display: "1 GB".into(),
        drive_type: zf_repacker_core::sd::DriveKind::SdCard,
        protocol: String::new(),
        path: temp.path().into(),
        is_nikon_hint: false,
        mount_id,
    };
    app.detected_volumes = vec![card];

    let mut frame = eframe::Frame::_new_kittest();
    let started = Instant::now();
    app.refresh_sd_volumes();
    app.refresh_sapp_usb_ports();
    // Chosen while the scans run.
    app.mod_stage_sd_target = temp.path().display().to_string();
    app.sapp_tty_override = "chosen".into();
    for _ in 0..5 {
        app.sapp_last_port_scan = Instant::now() - Duration::from_secs(5);
        let _ = ctx.run(egui::RawInput::default(), |ctx| app.update(ctx, &mut frame));
    }
    assert!(started.elapsed() < Duration::from_secs(30), "the window waited");
    assert!(app.drive_scan.running() && app.port_scan.running());
    assert_eq!(app.detected_volumes.len(), 1);
    assert_eq!(app.sapp_detected_ports, ["old"]);
    // The threads can still be on their way to the stand-ins.
    while DRIVES.load(Ordering::SeqCst) == 0 || PORTS.load(Ordering::SeqCst) == 0 {
        assert!(started.elapsed() < Duration::from_secs(30), "a scan did not start");
        std::thread::sleep(Duration::from_millis(5));
    }
    assert_eq!(DRIVES.load(Ordering::SeqCst), 1);
    assert_eq!(PORTS.load(Ordering::SeqCst), 1);

    drop(gates);
    app.set_tab(ActiveTab::ModStudio);
    finish_scans(&mut app, &ctx);
    assert_eq!(app.sapp_detected_ports, ["old"], "no answer keeps the list");
    assert_eq!(app.selected_tty(), Some("chosen"));
    // On Windows the drive cannot be recognized by this made-up identity.
    #[cfg(unix)]
    assert!(app.selected_sd_volume().is_some(), "a late list removed the chosen card");
}

/// A drive that does not answer keeps the list, but no card counts as chosen.
#[test]
fn an_unanswered_drive_scan_keeps_the_list_and_drops_the_choice() {
    fn hung() -> Option<Vec<DetectedVolume>> {
        None
    }
    fn answered() -> Option<Vec<DetectedVolume>> {
        Some(Vec::new())
    }
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    finish_scans(&mut app, &ctx);
    app.preview_usb("drive");
    let card = app.detected_volumes[0].path.clone();
    app.mod_stage_sd_target = card.display().to_string();
    assert!(app.selected_sd_volume().is_some());
    app.drive_scan.find = hung;
    app.refresh_sd_volumes();
    finish_scans(&mut app, &ctx);
    assert!(app.drives_unanswered && !app.drive_scan.running());
    assert_eq!(app.detected_volumes.len(), 1);
    assert!(app.selected_sd_volume().is_none() && !app.can_stage());
    app.drive_scan.find = answered;
    app.refresh_sd_volumes();
    finish_scans(&mut app, &ctx);
    assert!(!app.drives_unanswered && app.detected_volumes.is_empty());
}

/// The next card in a reader can get the device name of the unreadable one before it.
#[test]
#[cfg(target_os = "macos")]
fn a_chosen_unreadable_card_is_dropped_when_it_is_not_listed_any_more() {
    use std::os::unix::fs::MetadataExt;
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    finish_scans(&mut app, &ctx);
    app.preview_usb("drive");
    // Only the name and number of the system disk are looked at, never its content.
    let device = PathBuf::from("/dev/disk0");
    let mut unreadable = app.detected_volumes[0].clone();
    unreadable.path = device.clone();
    unreadable.mount_id = Some(fs::metadata(&device).unwrap().rdev());
    assert!(unreadable.still_mounted());
    let mut readable = app.detected_volumes[0].clone();
    readable.path = temp.path().into();
    let mut bigger = unreadable.clone();
    bigger.capacity_bytes *= 2;
    for found in [readable, bigger] {
        app.detected_volumes = vec![unreadable.clone()];
        app.mod_stage_sd_target = device.display().to_string();
        app.open_review(Review::Format(device.clone(), CardFormat::Sapp));
        app.drive_ask = Some(unreadable.clone());
        app.show_volumes(Some(vec![found]));
        assert!(app.mod_stage_sd_target.is_empty() && app.sapp_review.is_none());
        assert!(app.drive_ask.is_none(), "the open question still names the old card");
    }
}

/// A list that comes in while the format window is open keeps its warning about photos.
#[test]
fn a_new_drive_list_keeps_the_photo_warning_of_an_open_format_window() {
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    finish_scans(&mut app, &ctx);
    app.preview_usb("drive");
    let card = temp.path().join("card");
    fs::create_dir_all(card.join("DCIM/100NZF__")).unwrap();
    fs::write(card.join("DCIM/100NZF__/DSC_0001.NEF"), b"x").unwrap();
    let mut volume = app.detected_volumes[0].clone();
    volume.path = card.clone();
    app.detected_volumes = vec![volume.clone()];
    app.mod_stage_sd_target = card.display().to_string();
    app.open_review(Review::Format(card, CardFormat::Gpt));
    app.show_volumes(Some(vec![volume]));
    assert!(app.sapp_review.is_some());
    assert!(app.sapp_card.as_ref().is_some_and(|(_, c)| c.has_photos));
}

/// A scan that panics still wakes the window, and the one asked for meanwhile runs.
/// That second one leaves what was opened in the meantime.
#[test]
fn a_scan_asked_for_again_runs_after_a_panic_and_closes_nothing() {
    use std::sync::atomic::{AtomicUsize, Ordering};
    static SCANS: AtomicUsize = AtomicUsize::new(0);
    static DRIVES: std::sync::Mutex<Vec<DetectedVolume>> = std::sync::Mutex::new(Vec::new());
    fn panics_first() -> Option<Vec<DetectedVolume>> {
        assert!(SCANS.fetch_add(1, Ordering::SeqCst) > 0, "a stand-in scan that panics");
        Some(DRIVES.lock().unwrap().clone())
    }
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    finish_scans(&mut app, &ctx);
    app.preview_usb("drive");
    let (wake, woken) = mpsc::channel();
    app.repaint = egui::Context::default();
    app.repaint.set_request_repaint_callback(move |_| {
        let _ = wake.send(());
    });
    *DRIVES.lock().unwrap() = app.detected_volumes.clone();
    app.drive_scan.find = panics_first;
    app.refresh_sd_volumes();
    app.refresh_sd_volumes();
    app.drive_ask = Some(app.detected_volumes[0].clone());
    woken.recv_timeout(Duration::from_secs(30)).expect("the window was not woken");
    finish_scans(&mut app, &ctx);
    assert_eq!(SCANS.load(Ordering::SeqCst), 2);
    // Asked again, a question that is opened meanwhile stays open.
    app.preview_usb("drive");
    app.refresh_sd_volumes();
    app.refresh_sd_volumes();
    app.drive_ask = Some(app.detected_volumes[0].clone());
    finish_scans(&mut app, &ctx);
    assert_eq!(SCANS.load(Ordering::SeqCst), 4);
    assert!(app.drive_ask.is_some(), "the second scan closed the question");
}

/// A minimized or hidden window shows the question, and is told so once.
#[test]
fn a_close_question_brings_the_window_up_once() {
    use egui::ViewportCommand as Command;
    let temp = tempfile::tempdir().unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    app.preview_usb("writing");
    let mut frame = eframe::Frame::_new_kittest();
    let mut commands = Vec::new();
    for pass in 0..6 {
        let mut input = egui::RawInput::default();
        if pass == 1 || pass == 4 {
            let root = input.viewports.get_mut(&egui::ViewportId::ROOT).unwrap();
            root.events.push(egui::ViewportEvent::Close);
        }
        app.sapp_last_port_scan = Instant::now();
        let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
        commands.extend(output.viewport_output[&egui::ViewportId::ROOT].commands.clone());
    }
    assert_eq!(app.close_ask, Some(false));
    for command in [Command::Minimized(false), Command::Visible(true), Command::Focus] {
        assert_eq!(commands.iter().filter(|c| **c == command).count(), 1, "{command:?}: {commands:?}");
    }
}

/// Windows refuses to replace a write-protected file. A half-written camera must not wait for that.
#[test]
fn a_write_protected_note_does_not_stop_a_recovery() {
    let (ctx, root) = (egui::Context::default(), tempfile::tempdir().unwrap());
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(app.write_marker(), FIRMWARE_NOTE).unwrap();
    let mut rights = fs::metadata(app.write_marker()).unwrap().permissions();
    rights.set_readonly(true);
    fs::set_permissions(app.write_marker(), rights).unwrap();

    let note = Note { settings: Some("20261224-045636".into()), older: None, boot: false };
    app.note_open_write(&note).unwrap();
    assert_eq!(app.open_write(), Some(note));
}

/// Another program holds the note at the end of a write. The next start must not warn about it.
#[cfg(windows)]
#[test]
fn a_confirmed_note_that_was_in_use_is_deleted_when_the_app_closes() {
    use std::os::windows::fs::OpenOptionsExt;
    let (ctx, root) = (egui::Context::default(), tempfile::tempdir().unwrap());
    let mut app = setup(&ctx, root.path(), "en-US");
    fs::write(app.write_marker(), FIRMWARE_NOTE).unwrap();
    // Reading and writing are shared, deleting is not.
    let held = fs::OpenOptions::new().read(true).share_mode(3).open(app.write_marker()).unwrap();
    app.forget_unfinished_write();
    assert!(app.write_marker().exists());
    drop(held);
    app.delete_stale_notes();
    assert!(!app.write_marker().exists());
}

/// Every text of the page, drawn as on a screen.
fn texts(app: &mut RepackerApp, ctx: &egui::Context) -> String {
    let mut frame = eframe::Frame::_new_kittest();
    let mut all = String::new();
    for _ in 0..3 {
        app.sapp_last_port_scan = Instant::now();
        let screen = egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.));
        let input = egui::RawInput { screen_rect: Some(screen), ..Default::default() };
        let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
        all = output.shapes.iter().filter_map(|s| match &s.shape {
            egui::Shape::Text(text) => Some(format!("{}\n", text.galley.text())),
            _ => None,
        }).collect();
    }
    all
}

/// The alarm stays on every page, in every mode and after a new start, until it is confirmed.
#[test]
fn the_bootloader_alarm_hides_every_other_advice() {
    use crate::views::sapp_flash::BOOT_CHANGED;
    let temp = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let cc = eframe::CreationContext::_new_kittest(ctx.clone());
    let start = || {
        let prefs = UserPrefs { language: "en-US".into(), reduce_motion: true, ..Default::default() };
        let mut app = RepackerApp::from_prefs(&cc, prefs, vec![], vec![]);
        app.open_folder(&ctx, temp.path());
        app.agreed = true;
        app.folder_chosen = true;
        app.set_tab(ActiveTab::SappFlash);
        app
    };
    let only_the_alarm = |app: &mut RepackerApp, case: &str| {
        let shown = texts(app, &ctx);
        assert!(shown.contains(BOOT_CHANGED), "{case}: {shown}");
        let rest = shown.replace(BOOT_CHANGED, "").to_lowercase();
        for wrong in ["switch the camera off", "switch it on", "unplug", "battery", "start sapp", "start recovery", "zflashkit", "already works"] {
            assert!(!rest.contains(wrong), "{case} says {wrong}: {shown}");
        }
    };
    // The line that the helper adds is the one that the app looks for.
    let helper = include_str!("../../../../../scripts/sapp/zf_sapp_usb.py");
    assert!(helper.contains(&format!("\nBOOT_NOTE = {BOOT_NOTE:?}\n")));
    assert!(helper.contains(&format!("\nWRITE_NOTE = {WRITE_NOTE:?}\n")));
    for settings in [false, true] {
        let mut app = start();
        // Without a helper no job could start anyway.
        app.sapp_bundle = setup(&ctx, temp.path(), "en-US").sapp_bundle.clone();
        fs::write(temp.path().join("fake.py"), FAKE_HELPER).unwrap();
        let since = settings.then(|| "20261223-101500".to_string());
        app.note_open_write(&Note { settings: since.clone(), older: None, boot: false }).unwrap();
        app.usb_step = UsbStep::Write;
        let (tx, rx) = mpsc::channel();
        app.sapp_job = Some(SappBackgroundJob::new(SappJobKind::ApplyFlash, rx));
        // The log holds other advice from before the alarm.
        for line in ["Take it out for 10 seconds, start SAPP again".to_string(), format!("error: {BOOT_CHANGED}")] {
            tx.send(crate::sapp_runner::SappJobEvent::Line(format!("[stderr] {line}"))).unwrap();
        }
        tx.send(crate::sapp_runner::SappJobEvent::Finished { kind: SappJobKind::ApplyFlash, success: false, exit_code: 1 }).unwrap();
        finish(&mut app, &ctx);
        assert!(app.boot_alarm && fs::read_to_string(app.write_marker()).unwrap().contains(BOOT_NOTE));
        only_the_alarm(&mut app, "after the write");
        // The Tools menu, both recoveries and the way back to the normal mode.
        app.resume_recovery();
        assert!(!app.sapp_recovery_mode && app.snor_caution.is_none());
        only_the_alarm(&mut app, "recovery");
        app.enter_recovery(true);
        only_the_alarm(&mut app, "advanced recovery");
        app.set_recovery_mode(false);
        for step in [UsbStep::Card, UsbStep::Connect, UsbStep::Backup, UsbStep::Verify, UsbStep::Write] {
            app.usb_step = step;
            only_the_alarm(&mut app, "step");
        }
        for tab in [ActiveTab::ModStudio, ActiveTab::AfModels, ActiveTab::BuildEg, ActiveTab::SappFlash] {
            app.set_tab(tab);
            only_the_alarm(&mut app, "tab");
            assert!(texts(&mut app, &ctx).contains("The bootloader was repaired and checked"), "no way out");
            // No question opens over it.
            app.unusable_eg = Some((temp.path().join("x.bin"), crate::sapp_guard::NOT_REBUILT));
            app.snor_caution = Some(false);
            app.snor_unclear = Some((SnorSource { path: temp.path().into(), sha256: String::new() }, false));
            app.sha_check = Some(ShaCheck::default());
            (app.gpt_open, app.sd_backup_ask, app.fw_copy_review) = (true, true, true);
            app.open_review(Review::Write);
            only_the_alarm(&mut app, "questions");
            assert!(!app.dialog_open(), "the way out stays usable");
            // A dropped file is not looked at.
            let class = classify_input(temp.path());
            app.probe_tx.send(ProbeWorkerMsg::DroppedClassified { tab, items: vec![class] }).unwrap();
            app.status_hint = None;
            let folder = app.sapp_backup_dir.clone();
            app.poll_workers(&ctx);
            assert!(app.status_hint.is_none() && app.sapp_backup_dir == folder);
        }
        app.sapp_tty_override = "test-only".into();
        app.start_sapp_probe(&ctx);
        assert!(!app.is_sapp_running(), "no job starts");

        // A new start asks first, then shows the same page.
        let mut app = start();
        assert!(app.boot_alarm && app.unfinished_write && app.settings_open == since);
        only_the_alarm(&mut app, "reopened");
        app.unfinished_write = false;
        only_the_alarm(&mut app, "reopened page");

        // The way out ends the alarm, but not the unfinished write.
        app.clear_boot_alarm();
        assert!(!app.boot_alarm && app.unfinished_write && app.settings_open == since);
        assert!(!fs::read_to_string(app.write_marker()).unwrap().contains(BOOT_NOTE));
        assert!(texts(&mut app, &ctx).contains("The camera already works"));
        // Now the same job does start.
        app.sapp_bundle = setup(&ctx, temp.path(), "en-US").sapp_bundle.clone();
        app.sapp_tty_override = "test-only".into();
        app.start_sapp_probe(&ctx);
        assert!(app.is_sapp_running());
        finish(&mut app, &ctx);
        let mut app = start();
        assert!(!app.boot_alarm && app.unfinished_write);
        app.forget_unfinished_write();
        assert!(!app.write_open && !app.write_marker().exists());
    }
}

/// An unconfirmed write: the camera may still be in SAPP, so the start steps do not come first.
#[test]
fn the_connect_step_asks_for_the_lamp_while_a_write_is_open() {
    let temp = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    app.agreed = true;
    app.folder_chosen = true;
    app.sapp_recovery_mode = false;
    for (note, open) in [
        (None, false),
        (Some(Note { settings: None, older: None, boot: false }), true),
        (Some(Note { settings: Some("20261223-101500".into()), older: None, boot: false }), true),
        (Some(Note { settings: None, older: Some("20261223-101500".into()), boot: false }), true),
    ] {
        match &note {
            Some(note) => app.note_open_write(note).unwrap(),
            None => app.forget_unfinished_write(),
        }
        app.usb_step = UsbStep::Connect;
        let shown = texts(&mut app, &ctx);
        let lamp = shown.find("the camera is still in SAPP. Leave it on");
        assert_eq!(lamp.is_some(), open, "{note:?}: {shown}");
        assert!(!open || lamp < shown.find("2. Switch the camera off."), "{note:?}");
    }
}

/// The Tools menu goes the same way as Start recovery.
#[test]
fn recovery_from_the_tools_menu_asks_for_the_settings_too() {
    use egui::accesskit::{Action, ActionRequest, NodeId};
    let temp = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    ctx.enable_accesskit();
    let mut app = setup(&ctx, temp.path(), "en-US");
    app.agreed = true;
    app.folder_chosen = true;
    app.sapp_recovery_mode = false;
    app.usb_step = UsbStep::Connect;
    let mut frame = eframe::Frame::_new_kittest();
    let mut press = |app: &mut RepackerApp, label: &str| {
        let mut draw = |app: &mut RepackerApp, target: Option<NodeId>| {
            app.sapp_last_port_scan = Instant::now();
            let screen = egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280., 900.));
            let mut input = egui::RawInput { screen_rect: Some(screen), ..Default::default() };
            input.events.extend(target.map(|target| {
                egui::Event::AccessKitActionRequest(ActionRequest { action: Action::Click, target, data: None })
            }));
            let output = ctx.run(input, |ctx| app.update(ctx, &mut frame));
            let tree = output.platform_output.accesskit_update.expect("accessibility tree");
            tree.nodes.iter().find(|(_, node)| node.label() == Some(label)).map(|(id, _)| *id)
        };
        draw(app, None);
        let button = draw(app, None).unwrap_or_else(|| panic!("no {label}"));
        draw(app, Some(button));
    };
    for settings in [true, false] {
        app.settings_open = settings.then(|| "20261223-101500".into());
        press(&mut app, "Tools ▼");
        press(&mut app, "Recovery · Restore firmware (EG)…");
        assert_eq!(app.snor_caution.is_some(), settings);
        assert_eq!(app.sapp_recovery_mode, !settings);
        if settings {
            assert!(texts(&mut app, &ctx).contains("The settings then stay half-written."));
            app.snor_caution = None;
        }
    }
}

/// The app was closed during the write. Its helper goes on, finds the change and adds it to the note.
#[test]
fn an_alarm_that_the_helper_noted_is_shown() {
    let temp = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
    let ctx = egui::Context::default();
    let mut app = setup(&ctx, temp.path(), "en-US");
    let sapp = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../scripts/sapp");
    let helper = |app: &RepackerApp| {
        let run = "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1])
import pathlib, zf_sapp_usb; zf_sapp_usb._note_boot_changed(pathlib.Path(sys.argv[2]))";
        let python = &app.sapp_bundle.as_ref().unwrap().python_bin;
        let done = std::process::Command::new(python).args(["-c", run]).arg(&sapp).arg(temp.path()).status();
        assert!(done.unwrap().success());
    };
    helper(&app);
    assert!(!app.write_marker().exists(), "only the app makes the note");
    for settings in [None, Some("20261223-101500".to_string())] {
        let note = Note { settings, older: None, boot: false };
        app.forget_unfinished_write();
        app.note_open_write(&note).unwrap();
        helper(&app);
        // An app that was opened before the helper ended sees it as well.
        assert!(!app.boot_alarm);
        app.last_note_look -= Duration::from_secs(2);
        app.poll_workers(&ctx);
        assert!(app.boot_alarm && app.settings_open == note.settings);
        let mut next = setup(&ctx, temp.path(), "en-US");
        next.open_folder(&ctx, temp.path());
        assert!(next.boot_alarm && next.unfinished_write && next.settings_open == note.settings);
    }
}
