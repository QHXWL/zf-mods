//! OS integration only. Installation, review and build decisions stay in the shared app.
use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
#[cfg(any(all(test, unix), target_os = "macos"))]
use zf_repacker_core::sd::output_within;
use std::sync::atomic::{AtomicBool, Ordering};

#[cfg(target_os = "macos")]
pub const REVEAL_LABEL: &str = "Reveal in Finder";
#[cfg(not(target_os = "macos"))]
pub const REVEAL_LABEL: &str = "Open containing folder";
#[cfg(target_os = "macos")]
pub const SHORTCUTS: &str = "Cmd+1..5 steps · Cmd+Shift+D theme · Drop files anywhere";
#[cfg(not(target_os = "macos"))]
pub const SHORTCUTS: &str = "Ctrl+1..5 steps · Ctrl+Shift+D theme · Drop files anywhere";

/// In points. `fit_pages` in app.rs draws the pages smaller in a small window.
const SMALLEST_WINDOW: [f32; 2] = [640.0, 450.0];

/// Compute initial and minimum logical window sizes, clamped to the desktop work area on Windows.
pub fn initial_window_sizes() -> ([f32; 2], [f32; 2]) {
    #[cfg(windows)]
    {
        #[repr(C)]
        struct Rect {
            left: i32,
            top: i32,
            right: i32,
            bottom: i32,
        }
        #[link(name = "user32")]
        unsafe extern "system" {
            fn SystemParametersInfoW(
                action: u32,
                param: u32,
                pv_param: *mut Rect,
                win_ini: u32,
            ) -> i32;
            fn GetDpiForSystem() -> u32;
        }
        const SPI_GETWORKAREA: u32 = 0x0030;
        let mut rect = Rect {
            left: 0,
            top: 0,
            right: 0,
            bottom: 0,
        };
        // SAFETY: `rect` is a valid writable `RECT` buffer for `SPI_GETWORKAREA`.
        if unsafe { SystemParametersInfoW(SPI_GETWORKAREA, 0, &mut rect, 0) } != 0 {
            let dpi = unsafe { GetDpiForSystem() }.max(96) as f32;
            let scale = dpi / 96.0;
            let work_w = ((rect.right - rect.left).max(640) as f32) / scale;
            let work_h = ((rect.bottom - rect.top).max(480) as f32) / scale;
            return fit_window(work_w, work_h);
        }
    }
    ([1280.0, 900.0], SMALLEST_WINDOW)
}

/// Window size and smallest size for a work area, in points of the system scaling.
#[cfg(any(windows, test))]
pub fn fit_window(work_w: f32, work_h: f32) -> ([f32; 2], [f32; 2]) {
    let max_w = (work_w * 0.94).max(320.0);
    let max_h = (work_h - 48.0).min(work_h * 0.92).max(200.0);
    let size = [1280.0_f32.min(max_w), 900.0_f32.min(max_h)];
    (size, [SMALLEST_WINDOW[0].min(size[0]), SMALLEST_WINDOW[1].min(size[1])])
}

#[cfg(windows)]
#[repr(C)]
struct Guid {
    data1: u32,
    data2: u16,
    data3: u16,
    data4: [u8; 8],
}

#[cfg(windows)]
fn windows_known_folder(folder_id: &Guid) -> Option<PathBuf> {
    use std::ffi::OsString;
    use std::os::windows::ffi::OsStringExt;
    #[link(name = "shell32")]
    unsafe extern "system" {
        fn SHGetKnownFolderPath(
            rfid: *const Guid,
            flags: u32,
            token: *mut std::ffi::c_void,
            out_path: *mut *mut u16,
        ) -> i32;
    }
    #[link(name = "ole32")]
    unsafe extern "system" {
        fn CoTaskMemFree(pv: *mut std::ffi::c_void);
    }
    let mut ptr: *mut u16 = std::ptr::null_mut();
    // SAFETY: `folder_id` is a valid GUID and `ptr` receives a CoTaskMem-allocated UTF-16 string.
    let hr = unsafe { SHGetKnownFolderPath(folder_id, 0, std::ptr::null_mut(), &mut ptr) };
    if hr != 0 || ptr.is_null() {
        return None;
    }
    let mut len = 0usize;
    // SAFETY: `ptr` is a NUL-terminated UTF-16 string allocated by `SHGetKnownFolderPath`.
    unsafe {
        while *ptr.add(len) != 0 {
            len += 1;
        }
        let slice = std::slice::from_raw_parts(ptr, len);
        let path = PathBuf::from(OsString::from_wide(slice));
        CoTaskMemFree(ptr.cast());
        (!path.as_os_str().is_empty()).then_some(path)
    }
}

static BUSY: AtomicBool = AtomicBool::new(false);
static QUIT_ASKED: AtomicBool = AtomicBool::new(false);

/// While busy, quitting must be confirmed in the app first.
pub fn set_busy(busy: bool) {
    BUSY.store(busy, Ordering::SeqCst);
}

/// True once after Command+Q, Quit in the Dock or a logout was held back.
pub fn quit_asked() -> bool {
    QUIT_ASKED.swap(false, Ordering::SeqCst)
}

/// Command+Q ends a Mac app without closing its window first, so the window
/// never gets to ask. Answer `applicationShouldTerminate:` instead. Windows
/// sends Alt+F4 through the window, where the app already asks.
#[cfg(target_os = "macos")]
pub fn guard_quit(cc: &eframe::CreationContext<'_>) {
    use std::ffi::{c_char, c_void};
    type Answer = extern "C" fn(*mut c_void, *mut c_void, *mut c_void) -> usize;
    #[link(name = "objc")]
    unsafe extern "C" {
        fn objc_getClass(name: *const c_char) -> *mut c_void;
        fn sel_registerName(name: *const c_char) -> *mut c_void;
        fn class_addMethod(
            class: *mut c_void,
            name: *mut c_void,
            code: Answer,
            types: *const c_char,
        ) -> bool;
    }
    static WINDOW: std::sync::OnceLock<eframe::egui::Context> = std::sync::OnceLock::new();
    extern "C" fn answer(_: *mut c_void, _: *mut c_void, app: *mut c_void) -> usize {
        const CANCEL: usize = 0;
        const NOW: usize = 1;
        if !BUSY.load(Ordering::SeqCst) {
            return NOW;
        }
        QUIT_ASKED.store(true, Ordering::SeqCst);
        // The window commands cannot show a hidden app, or bring it in front of another.
        // SAFETY: `app` is the shared application, on the main thread.
        unsafe {
            let unhide: extern "C" fn(objc::Id, objc::Id, objc::Id) =
                std::mem::transmute(objc::objc_msgSend as *const ());
            let activate: extern "C" fn(objc::Id, objc::Id, bool) =
                std::mem::transmute(objc::objc_msgSend as *const ());
            unhide(app, objc::selector(c"unhide:"), std::ptr::null_mut());
            activate(app, objc::selector(c"activateIgnoringOtherApps:"), true);
        }
        if let Some(ctx) = WINDOW.get() {
            ctx.request_repaint();
        }
        CANCEL
    }
    let _ = WINDOW.set(cc.egui_ctx.clone());
    // SAFETY: the class is winit's application delegate, which has no such method. The
    // signature matches NSUInteger (id, SEL, NSApplication *) on 64-bit systems.
    unsafe {
        let class = objc_getClass(c"WinitApplicationDelegate".as_ptr());
        if !class.is_null() {
            let name = sel_registerName(c"applicationShouldTerminate:".as_ptr());
            class_addMethod(class, name, answer, c"Q@:@".as_ptr());
        }
    }
}

/// Signing out or shutting down ends a Windows app without closing its window, and winit
/// does not answer the question that Windows asks first. Answer it here.
#[cfg(windows)]
pub fn guard_quit(cc: &eframe::CreationContext<'_>) {
    use wgpu::rwh::{HasWindowHandle, RawWindowHandle};
    type Answer = unsafe extern "system" fn(isize, u32, usize, isize, usize, usize) -> isize;
    #[link(name = "comctl32")]
    extern "system" {
        fn SetWindowSubclass(window: isize, answer: Answer, id: usize, data: usize) -> i32;
        fn DefSubclassProc(window: isize, message: u32, wparam: usize, lparam: isize) -> isize;
    }
    #[link(name = "user32")]
    extern "system" {
        fn ShutdownBlockReasonCreate(window: isize, reason: *const u16) -> i32;
        fn ShutdownBlockReasonDestroy(window: isize) -> i32;
    }
    static WINDOW: std::sync::OnceLock<eframe::egui::Context> = std::sync::OnceLock::new();
    unsafe extern "system" fn answer(
        window: isize, message: u32, wparam: usize, lparam: isize, _: usize, _: usize,
    ) -> isize {
        const WM_QUERYENDSESSION: u32 = 0x0011;
        if message == WM_QUERYENDSESSION {
            if BUSY.load(Ordering::SeqCst) {
                let reason: Vec<u16> = crate::theme::locale::t("The app is still working. Close it?")
                    .encode_utf16()
                    .chain([0])
                    .collect();
                ShutdownBlockReasonCreate(window, reason.as_ptr());
                QUIT_ASKED.store(true, Ordering::SeqCst);
                if let Some(ctx) = WINDOW.get() {
                    ctx.request_repaint();
                }
                return 0;
            }
            ShutdownBlockReasonDestroy(window);
        }
        DefSubclassProc(window, message, wparam, lparam)
    }
    let _ = WINDOW.set(cc.egui_ctx.clone());
    if let Ok(RawWindowHandle::Win32(handle)) = cc.window_handle().map(|h| h.as_raw()) {
        // SAFETY: this thread owns the window, and `answer` lives as long as the program.
        unsafe { SetWindowSubclass(handle.hwnd.get(), answer, 1, 0) };
    }
}

#[cfg(not(any(target_os = "macos", windows)))]
pub fn guard_quit(_cc: &eframe::CreationContext<'_>) {}

/// What Command+Q does. Only the window check uses it.
#[cfg(target_os = "macos")]
pub fn send_quit() {
    use std::ffi::{c_char, c_void};
    #[link(name = "objc")]
    unsafe extern "C" {
        fn objc_getClass(name: *const c_char) -> *mut c_void;
        fn sel_registerName(name: *const c_char) -> *mut c_void;
        fn objc_msgSend();
    }
    // SAFETY: plain messages to the shared application on the main thread.
    unsafe {
        let shared: extern "C" fn(*mut c_void, *mut c_void) -> *mut c_void =
            std::mem::transmute(objc_msgSend as *const ());
        let quit: extern "C" fn(*mut c_void, *mut c_void, *mut c_void) =
            std::mem::transmute(objc_msgSend as *const ());
        let app = shared(
            objc_getClass(c"NSApplication".as_ptr()),
            sel_registerName(c"sharedApplication".as_ptr()),
        );
        quit(app, sel_registerName(c"terminate:".as_ptr()), std::ptr::null_mut());
    }
}

/// The one folder the user chose. Backups, builds, settings and temporary files
/// go there. The app writes nowhere else on this computer.
static FOLDER: std::sync::RwLock<Option<PathBuf>> = std::sync::RwLock::new(None);
pub const TEMP_PREFIX: &str = "zf-tmp-";

pub fn set_folder(folder: &Path) {
    *FOLDER.write().unwrap_or_else(|e| e.into_inner()) = Some(folder.into());
    // Copies left behind if the app was closed by force.
    let day = std::time::Duration::from_secs(24 * 3600);
    for entry in fs::read_dir(folder.join("temp")).into_iter().flatten().flatten() {
        let ours = entry.file_name().to_string_lossy().starts_with(TEMP_PREFIX);
        let old = entry
            .metadata()
            .and_then(|m| m.modified())
            .is_ok_and(|t| t.elapsed().is_ok_and(|age| age > day));
        if ours && old {
            let _ = fs::remove_file(entry.path());
        }
    }
}

/// Folder for temporary files, inside the chosen folder.
pub fn temp_dir() -> Option<PathBuf> {
    if cfg!(test) {
        return Some(std::env::temp_dir());
    }
    let dir = FOLDER
        .read()
        .unwrap_or_else(|e| e.into_inner())
        .as_ref()?
        .join("temp");
    fs::create_dir_all(&dir).ok()?;
    Some(dir)
}

/// An empty slot of a card reader must not open a "There is no disk in the drive" box.
/// The helper programs inherit this.
#[cfg(windows)]
pub fn no_disk_boxes() {
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn SetErrorMode(mode: u32) -> u32;
    }
    const SEM_FAILCRITICALERRORS: u32 = 0x0001;
    // SAFETY: takes a plain bitmask and changes only this process.
    unsafe {
        SetErrorMode(SEM_FAILCRITICALERRORS);
    }
}

/// A program without a console would otherwise end without a word.
#[cfg(windows)]
pub fn show_start_error(reason: &str) {
    rfd::MessageDialog::new()
        .set_level(rfd::MessageLevel::Error)
        .set_title("Zf Firmware Studio")
        .set_description(format!(
            "The app cannot open its window. It needs 64-bit Windows 10 or 11 with Direct3D 12. \
             Install the Windows updates and the graphics driver, then try again.\n\n{reason}"
        ))
        .show();
}

/// The folder that earlier versions used by default, if it exists.
pub fn earlier_folder() -> Option<PathBuf> {
    #[cfg(windows)]
    let documents = {
        // FOLDERID_Documents = {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
        const FOLDERID_DOCUMENTS: Guid = Guid {
            data1: 0xFDD3_9AD0,
            data2: 0x238F,
            data3: 0x46AF,
            data4: [0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7],
        };
        windows_known_folder(&FOLDERID_DOCUMENTS)?
    };
    #[cfg(not(windows))]
    let documents = std::env::home_dir()?.join("Documents");
    Some(documents.join("ZfSappBackups")).filter(|p| p.is_dir())
}

fn is_system_folder(dir: &Path) -> bool {
    let mut roots: Vec<PathBuf> = Vec::new();
    #[cfg(windows)]
    {
        for name in ["SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"] {
            roots.extend(std::env::var_os(name).map(PathBuf::from));
        }
        roots.extend(std::env::home_dir().map(|h| h.join("AppData")));
        // Canonical Windows paths start with \\?\.
        roots.extend(roots.clone().iter().filter_map(|r| r.canonicalize().ok()));
    }
    #[cfg(not(windows))]
    {
        roots.extend(
            [
                "/System", "/Library", "/Applications", "/private", "/usr", "/bin", "/sbin", "/etc",
                "/var", "/tmp", "/opt", "/dev", "/boot",
            ]
            .map(PathBuf::from),
        );
        roots.extend(std::env::home_dir().map(|h| h.join("Library")));
    }
    dir.parent().is_none()
        || roots.iter().any(|root| dir.starts_with(root))
        || dir.ancestors().any(|p| p.extension().is_some_and(|e| e == "app"))
}

/// Why a folder cannot hold the app's files.
pub fn folder_problem(
    dir: &Path,
    volumes: &[zf_repacker_core::sd::DetectedVolume],
    unlisted: bool,
) -> Option<&'static str> {
    let Ok(real) = dir.canonicalize() else {
        return Some("This folder does not exist.");
    };
    if !real.is_dir() || !dir.is_absolute() {
        return Some("This folder does not exist.");
    }
    if volumes
        .iter()
        .any(|v| dir.starts_with(&v.path) && (v.drive_type.is_sd_card() || v.path.join("DCIM").is_dir()))
        || (unlisted && zf_repacker_core::sd::on_card(&real))
    {
        return Some("This folder is on a memory card. Choose a folder on the computer or on another drive.");
    }
    if is_system_folder(&real) {
        return Some("This is a system folder. Choose a folder of your own, for example in Documents.");
    }
    if tempfile::Builder::new().prefix(TEMP_PREFIX).tempfile_in(dir).is_err() {
        return Some("The app cannot write to this folder. Choose another one.");
    }
    None
}

/// The local time in the form of the session folder names, which Python's datetime.now() makes.
pub fn local_stamp(time: std::time::SystemTime) -> String {
    let secs = time.duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_secs());
    let [year, month, day, hour, minute, second] = local_parts(secs);
    format!("{year:04}{month:02}{day:02}-{hour:02}{minute:02}{second:02}")
}

#[cfg(unix)]
fn local_parts(secs: u64) -> [i32; 6] {
    use std::ffi::{c_char, c_int, c_long};
    #[repr(C)]
    struct Tm {
        // Second, minute, hour, day, month, year, weekday, day of the year, summer time.
        fields: [c_int; 9],
        offset: c_long,
        zone: *const c_char,
    }
    unsafe extern "C" {
        fn localtime_r(time: *const c_long, out: *mut Tm) -> *mut Tm;
    }
    let time = secs as c_long;
    let mut tm = Tm { fields: [0; 9], offset: 0, zone: std::ptr::null() };
    if unsafe { localtime_r(&time, &mut tm) }.is_null() {
        return [0; 6];
    }
    let [second, minute, hour, day, month, year, ..] = tm.fields;
    [year + 1900, month + 1, day, hour, minute, second]
}

#[cfg(windows)]
fn local_parts(secs: u64) -> [i32; 6] {
    // Year, month, weekday, day, hour, minute, second, millisecond.
    type SystemTime = [u16; 8];
    unsafe extern "system" {
        fn FileTimeToSystemTime(file: *const u64, out: *mut SystemTime) -> i32;
        fn SystemTimeToTzSpecificLocalTime(
            zone: *const std::ffi::c_void,
            utc: *const SystemTime,
            local: *mut SystemTime,
        ) -> i32;
    }
    // Steps of 100 ns since 1601.
    let file = secs * 10_000_000 + 116_444_736_000_000_000;
    let (mut utc, mut local) = ([0; 8], [0; 8]);
    let ok = unsafe {
        FileTimeToSystemTime(&file, &mut utc) != 0
            && SystemTimeToTzSpecificLocalTime(std::ptr::null(), &utc, &mut local) != 0
    };
    if !ok {
        return [0; 6];
    }
    let [year, month, _, day, hour, minute, second, _] = local.map(i32::from);
    [year, month, day, hour, minute, second]
}

/// Normalize serial port names (`com3`, `\\.\COM10` -> `COM3`, `COM10` on Windows).
pub fn normalize_tty(raw: &str) -> String {
    let trimmed = raw.trim();
    #[cfg(windows)]
    {
        let bare = trimmed.strip_prefix(r"\\.\").unwrap_or(trimmed);
        match bare.split_at_checked(3) {
            Some((com, number)) if com.eq_ignore_ascii_case("COM") && !number.is_empty() => {
                format!("COM{number}")
            }
            _ => bare.to_string(),
        }
    }
    #[cfg(not(windows))]
    {
        trimmed.to_string()
    }
}

/// One message to an Objective-C object, typed by the caller.
#[cfg(target_os = "macos")]
mod objc {
    use std::ffi::{c_char, c_void, CStr};
    pub type Id = *mut c_void;
    #[link(name = "objc")]
    unsafe extern "C" {
        fn objc_getClass(name: *const c_char) -> Id;
        fn sel_registerName(name: *const c_char) -> Id;
        pub fn objc_msgSend();
        pub fn objc_autoreleasePoolPush() -> Id;
        pub fn objc_autoreleasePoolPop(pool: Id);
    }
    #[link(name = "Foundation", kind = "framework")]
    unsafe extern "C" {}

    pub fn class(name: &CStr) -> Id {
        // SAFETY: the name ends with a zero. An unknown class is a null pointer.
        unsafe { objc_getClass(name.as_ptr()) }
    }

    pub fn selector(name: &CStr) -> Id {
        // SAFETY: the name ends with a zero.
        unsafe { sel_registerName(name.as_ptr()) }
    }
}

/// Keeps the computer and this process at work during a camera or card job: no Windows
/// Modern Standby or sleep, and on a Mac no App Nap or idle sleep.
pub struct AwakeGuard {
    #[cfg(windows)]
    active: bool,
    #[cfg(target_os = "macos")]
    activity: objc::Id,
}

impl AwakeGuard {
    pub fn acquire() -> Self {
        Self::because(c"Camera or card job")
    }

    /// A Mac lists the reason beside the process (`pmset -g assertions`).
    fn because(_reason: &std::ffi::CStr) -> Self {
        #[cfg(windows)]
        {
            #[link(name = "kernel32")]
            unsafe extern "system" {
                fn SetThreadExecutionState(es_flags: u32) -> u32;
            }
            const ES_CONTINUOUS: u32 = 0x8000_0000;
            const ES_SYSTEM_REQUIRED: u32 = 0x0000_0001;
            const ES_AWAYMODE_REQUIRED: u32 = 0x0000_0040;
            // SAFETY: Win32 thread execution state API takes a plain bitmask.
            let prev = unsafe {
                SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED)
            };
            Self { active: prev != 0 }
        }
        #[cfg(target_os = "macos")]
        {
            use objc::{class, objc_msgSend, selector, Id};
            const NS_ACTIVITY_USER_INITIATED: u64 = 0x00FF_FFFF;
            // SAFETY: each cast matches the method. The pool frees what the calls return,
            // and `retain` keeps the activity until `drop`.
            let activity = unsafe {
                let pool = objc::objc_autoreleasePoolPush();
                let send: extern "C" fn(Id, Id) -> Id = std::mem::transmute(objc_msgSend as *const ());
                let text: extern "C" fn(Id, Id, *const std::ffi::c_char) -> Id =
                    std::mem::transmute(objc_msgSend as *const ());
                let begin: extern "C" fn(Id, Id, u64, Id) -> Id =
                    std::mem::transmute(objc_msgSend as *const ());
                let process = send(class(c"NSProcessInfo"), selector(c"processInfo"));
                let reason = text(class(c"NSString"), selector(c"stringWithUTF8String:"), _reason.as_ptr());
                let activity = begin(process, selector(c"beginActivityWithOptions:reason:"), NS_ACTIVITY_USER_INITIATED, reason);
                let activity = send(activity, selector(c"retain"));
                objc::objc_autoreleasePoolPop(pool);
                activity
            };
            Self { activity }
        }
        #[cfg(not(any(windows, target_os = "macos")))]
        {
            Self {}
        }
    }
}

impl Drop for AwakeGuard {
    fn drop(&mut self) {
        #[cfg(target_os = "macos")]
        // SAFETY: `activity` came from `beginActivityWithOptions:reason:` and is ended once.
        unsafe {
            use objc::{class, objc_msgSend, selector, Id};
            let pool = objc::objc_autoreleasePoolPush();
            let send: extern "C" fn(Id, Id) -> Id = std::mem::transmute(objc_msgSend as *const ());
            let end: extern "C" fn(Id, Id, Id) = std::mem::transmute(objc_msgSend as *const ());
            let process = send(class(c"NSProcessInfo"), selector(c"processInfo"));
            end(process, selector(c"endActivity:"), self.activity);
            send(self.activity, selector(c"release"));
            objc::objc_autoreleasePoolPop(pool);
        }
        #[cfg(windows)]
        if self.active {
            #[link(name = "kernel32")]
            unsafe extern "system" {
                fn SetThreadExecutionState(es_flags: u32) -> u32;
            }
            const ES_CONTINUOUS: u32 = 0x8000_0000;
            // SAFETY: resets thread execution state back to default.
            unsafe {
                let _ = SetThreadExecutionState(ES_CONTINUOUS);
            }
        }
    }
}

pub fn worker_command(path: &Path) -> Command {
    let mut command = Command::new(path);
    // Helper programs keep their temporary files in the chosen folder, too.
    if let Some(dir) = temp_dir() {
        for name in ["TMPDIR", "TMP", "TEMP"] {
            command.env(name, &dir);
        }
    }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    command
}

pub fn python_command(path: &Path) -> Command {
    let mut command = worker_command(path);
    command.args(["-I", "-B", "-u", "-X", "utf8"]);
    // Python would follow it, but `local_parts` asks Windows. Both times are compared.
    #[cfg(windows)]
    command.env_remove("TZ");
    command
}

pub fn python(sapp_dir: &Path, packaged: bool) -> Result<PathBuf, String> {
    if packaged && cfg!(any(windows, target_os = "macos")) {
        let bin = sapp_dir.join(if cfg!(windows) {
            "runtime/python.exe"
        } else {
            "runtime/bin/python3"
        });
        return if bin.is_file() {
            Ok(bin)
        } else {
            Err(format!("Missing runtime: {}", bin.display()))
        };
    }
    // Source runs can use a developer interpreter. Releases never search PATH.
    #[cfg(windows)]
    let candidates = ["python.exe", "python3.exe"];
    #[cfg(not(windows))]
    let candidates = [
        "python3",
        "/opt/homebrew/bin/python3",
        "/usr/local/bin/python3",
    ];
    candidates
        .into_iter()
        .map(PathBuf::from)
        .find(|bin| {
            worker_command(bin)
                .args([
                    "-I",
                    "-c",
                    "import sys; sys.exit(sys.version_info < (3, 9))",
                ])
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status()
                .is_ok_and(|s| s.success())
        })
        .ok_or_else(|| "USB SAPP requires Python 3.9 or later.".into())
}

#[cfg(windows)]
fn normalize_explorer_path(path: &Path) -> String {
    let raw = path.display().to_string().replace('/', "\\");
    if let Some(unc) = raw.strip_prefix(r"\\?\UNC\") {
        format!(r"\\{unc}")
    } else if let Some(stripped) = raw.strip_prefix(r"\\?\") {
        stripped.to_string()
    } else {
        raw
    }
}

/// Rust quotes only spaces, but Explorer also splits its command line at commas.
#[cfg(windows)]
fn explorer_arguments(path: &Path) -> String {
    let norm = normalize_explorer_path(path);
    if path.is_file() {
        format!("/select,\"{norm}\"")
    } else if norm.ends_with('\\') {
        norm // The root of a drive. A quote after the backslash could count as text.
    } else {
        format!("\"{norm}\"")
    }
}

/// Open the built folder or select the built file in Finder / Explorer / file manager.
pub fn reveal(path: &Path) {
    #[cfg(target_os = "macos")]
    {
        if path.is_file() {
            let _ = Command::new("open").arg("-R").arg(path).spawn();
        } else {
            let _ = Command::new("open").arg(path).spawn();
        }
    }
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        let _ = Command::new("explorer.exe").raw_arg(explorer_arguments(path)).spawn();
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        let dir = if path.is_file() {
            path.parent().unwrap_or(path)
        } else {
            path
        };
        let _ = Command::new("xdg-open").arg(dir).spawn();
    }
}

#[cfg(windows)]
fn windows_detect_usb_sapp_ports() -> Vec<String> {
    use std::ffi::c_void;

    #[repr(C)]
    struct SpDevinfoData {
        cb_size: u32,
        class_guid: Guid,
        dev_inst: u32,
        reserved: usize,
    }

    #[link(name = "setupapi")]
    unsafe extern "system" {
        fn SetupDiGetClassDevsW(
            class_guid: *const Guid,
            enumerator: *const u16,
            hwnd_parent: *mut c_void,
            flags: u32,
        ) -> *mut c_void;
        fn SetupDiEnumDeviceInfo(
            dev_info_set: *mut c_void,
            member_index: u32,
            dev_info_data: *mut SpDevinfoData,
        ) -> i32;
        fn SetupDiOpenDevRegKey(
            dev_info_set: *mut c_void,
            dev_info_data: *mut SpDevinfoData,
            scope: u32,
            hw_profile: u32,
            key_type: u32,
            sam_desired: u32,
        ) -> *mut c_void;
        fn SetupDiGetDeviceRegistryPropertyW(
            dev_info_set: *mut c_void,
            dev_info_data: *mut SpDevinfoData,
            property: u32,
            property_reg_data_type: *mut u32,
            property_buffer: *mut u8,
            property_buffer_size: u32,
            required_size: *mut u32,
        ) -> i32;
        fn SetupDiDestroyDeviceInfoList(dev_info_set: *mut c_void) -> i32;
    }

    #[link(name = "advapi32")]
    unsafe extern "system" {
        fn RegQueryValueExW(
            hkey: *mut c_void,
            value_name: *const u16,
            reserved: *mut u32,
            reg_type: *mut u32,
            data: *mut u8,
            cb_data: *mut u32,
        ) -> i32;
        fn RegCloseKey(hkey: *mut c_void) -> i32;
    }

    // GUID_DEVINTERFACE_COMPORT = {86E0D1E0-8089-11D0-9CE4-08003E301F73}
    const GUID_DEVINTERFACE_COMPORT: Guid = Guid {
        data1: 0x86E0_D1E0,
        data2: 0x8089,
        data3: 0x11D0,
        data4: [0x9C, 0xE4, 0x08, 0x00, 0x3E, 0x30, 0x1F, 0x73],
    };
    const DIGCF_PRESENT: u32 = 0x0000_0002;
    const DIGCF_DEVICEINTERFACE: u32 = 0x0000_0010;
    const DICS_FLAG_GLOBAL: u32 = 0x0000_0001;
    const DIREG_DEV: u32 = 0x0000_0001;
    const KEY_READ: u32 = 0x0002_0019;
    const SPDRP_HARDWAREID: u32 = 0x0000_0001;
    const INVALID_HANDLE_VALUE: *mut c_void = (-1isize) as *mut c_void;
    const PORT_NAME_W: [u16; 9] = [
        b'P' as u16,
        b'o' as u16,
        b'r' as u16,
        b't' as u16,
        b'N' as u16,
        b'a' as u16,
        b'm' as u16,
        b'e' as u16,
        0,
    ];

    let mut ports = Vec::new();

    // SAFETY: Standard Win32 SetupAPI device enumeration over present COM interfaces.
    let dev_set = unsafe {
        SetupDiGetClassDevsW(
            &GUID_DEVINTERFACE_COMPORT,
            std::ptr::null(),
            std::ptr::null_mut(),
            DIGCF_PRESENT | DIGCF_DEVICEINTERFACE,
        )
    };
    if !dev_set.is_null() && dev_set != INVALID_HANDLE_VALUE {
        let mut index = 0u32;
        loop {
            let mut info = SpDevinfoData {
                cb_size: std::mem::size_of::<SpDevinfoData>() as u32,
                class_guid: Guid {
                    data1: 0,
                    data2: 0,
                    data3: 0,
                    data4: [0; 8],
                },
                dev_inst: 0,
                reserved: 0,
            };
            if unsafe { SetupDiEnumDeviceInfo(dev_set, index, &mut info) } == 0 {
                break;
            }
            index += 1;

            let hkey = unsafe {
                SetupDiOpenDevRegKey(dev_set, &mut info, DICS_FLAG_GLOBAL, 0, DIREG_DEV, KEY_READ)
            };
            if hkey.is_null() || hkey == INVALID_HANDLE_VALUE {
                continue;
            }
            let mut port_buf = [0u16; 64];
            let mut cb_data = (port_buf.len() * 2) as u32;
            let mut reg_type = 0u32;
            let status = unsafe {
                RegQueryValueExW(
                    hkey,
                    PORT_NAME_W.as_ptr(),
                    std::ptr::null_mut(),
                    &mut reg_type,
                    port_buf.as_mut_ptr().cast(),
                    &mut cb_data,
                )
            };
            unsafe {
                RegCloseKey(hkey);
            }
            if status != 0 {
                continue;
            }
            let end = port_buf
                .iter()
                .position(|&c| c == 0)
                .unwrap_or((cb_data as usize / 2).min(port_buf.len()));
            let port_name = normalize_tty(&String::from_utf16_lossy(&port_buf[..end]));
            if !port_name
                .strip_prefix("COM")
                .is_some_and(|n| n.parse::<u16>().is_ok())
            {
                continue;
            }

            let mut hw_buf = [0u16; 512];
            let mut req = 0u32;
            let mut prop_type = 0u32;
            let has_hw = unsafe {
                SetupDiGetDeviceRegistryPropertyW(
                    dev_set,
                    &mut info,
                    SPDRP_HARDWAREID,
                    &mut prop_type,
                    hw_buf.as_mut_ptr().cast(),
                    (hw_buf.len() * 2) as u32,
                    &mut req,
                )
            } != 0;
            let hw_upper = if has_hw {
                let words = (req as usize / 2).min(hw_buf.len());
                String::from_utf16_lossy(&hw_buf[..words]).to_ascii_uppercase()
            } else {
                String::new()
            };
            if hw_upper.contains("BTHENUM") || hw_upper.contains("BTHMODEM") {
                continue;
            }
            if hw_upper.contains("VID_1209") && hw_upper.contains("PID_0001") {
                ports.push(port_name);
            }
        }
        unsafe {
            SetupDiDestroyDeviceInfoList(dev_set);
        }
    }

    let sort_dedup = |mut list: Vec<String>| -> Vec<String> {
        list.sort_by_key(|p| {
            p.strip_prefix("COM")
                .and_then(|n| n.parse::<u16>().ok())
                .unwrap_or(u16::MAX)
        });
        list.dedup();
        list
    };
    sort_dedup(ports)
}

/// The serial ports that belong to SAPP (USB identity 1209:0001) in the text that `ioreg -l` prints.
#[cfg(any(test, target_os = "macos"))]
fn sapp_ports_of_ioreg(text: &str) -> Vec<String> {
    let mut devices: Vec<(usize, u32, u32)> = Vec::new(); // depth, vendor, product
    let (mut depth, mut ports) = (0, Vec::new());
    for line in text.lines() {
        if let Some(at) = line.find("+-o ") {
            depth = at;
            devices.retain(|d| d.0 < depth);
            continue;
        }
        let Some((key, value)) = line.split_once(" = ") else {
            continue;
        };
        let key = key.trim_start_matches([' ', '|']);
        if key == "\"idVendor\"" || key == "\"idProduct\"" {
            if devices.last().is_none_or(|d| d.0 != depth) {
                devices.push((depth, 0, 0));
            }
            let (Some(device), Ok(id)) = (devices.last_mut(), value.trim().parse()) else {
                continue;
            };
            *(if key == "\"idVendor\"" { &mut device.1 } else { &mut device.2 }) = id;
        } else if key == "\"IOCalloutDevice\""
            && devices.last().is_some_and(|d| (d.1, d.2) == (0x1209, 0x0001))
        {
            ports.push(value.trim().trim_matches('"').to_owned());
        }
    }
    ports
}

/// What the system last said about the serial devices.
#[cfg(any(all(test, unix), target_os = "macos"))]
#[derive(Default)]
struct PortMemory {
    present: Vec<String>,
    ports: Vec<String>,
    answers: u8,
}

#[cfg(target_os = "macos")]
static PORTS: std::sync::Mutex<PortMemory> =
    std::sync::Mutex::new(PortMemory { present: Vec::new(), ports: Vec::new(), answers: 0 });

#[cfg(target_os = "macos")]
fn serial_devices() -> Vec<String> {
    let mut present: Vec<String> = fs::read_dir("/dev")
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .filter(|name| name.starts_with("cu.usbmodem"))
        .map(|name| format!("/dev/{name}"))
        .collect();
    present.sort();
    present
}

/// Nothing means that `ioreg` gave no result in time, not that there is no port.
#[cfg(any(all(test, unix), target_os = "macos"))]
fn mac_sapp_ports(
    memory: &std::sync::Mutex<PortMemory>,
    present: Vec<String>,
    ioreg: &mut Command,
    limit: std::time::Duration,
) -> Option<Vec<String>> {
    // The system is only asked again when the serial devices changed. A new device can need a
    // moment until its port is listed, so an empty answer is repeated a few times.
    // The lock is not held while the system answers: the window reads this too.
    {
        let mut last = memory.lock().unwrap_or_else(|e| e.into_inner());
        if last.present != present {
            *last = PortMemory { present: present.clone(), ..Default::default() };
        }
        if !last.ports.is_empty() || present.is_empty() || last.answers >= 10 {
            return Some(last.ports.clone());
        }
    }
    let ports = match output_within(ioreg, limit) {
        Ok(Some(out)) if out.status.success() => {
            let found = sapp_ports_of_ioreg(&String::from_utf8_lossy(&out.stdout));
            present.iter().filter(|p| found.contains(p)).cloned().collect()
        }
        Ok(None) => return None,
        _ => present.clone(), // the system does not tell
    };
    let mut last = memory.lock().unwrap_or_else(|e| e.into_inner());
    if last.present == present {
        last.answers += 1;
        last.ports.clone_from(&ports);
    }
    Some(ports)
}

/// The ports as far as they are known without waiting for the system. Nothing means
/// that the devices changed and only a new search can tell.
pub fn usb_ports_now() -> Option<Vec<String>> {
    #[cfg(target_os = "macos")]
    {
        let present = serial_devices();
        if present.is_empty() {
            return Some(present);
        }
        let last = PORTS.lock().unwrap_or_else(|e| e.into_inner());
        (last.present == present && last.answers > 0).then(|| last.ports.clone())
    }
    #[cfg(not(target_os = "macos"))]
    {
        detect_usb_sapp_ports()
    }
}

/// Enumerate the ports of a camera that runs SAPP. Opening another device's port could reset it.
/// Never opens the port so it cannot interfere with active USB transfers.
/// It can take seconds on a Mac. Nothing means that the system did not answer in time.
pub fn detect_usb_sapp_ports() -> Option<Vec<String>> {
    #[cfg(windows)]
    {
        Some(windows_detect_usb_sapp_ports())
    }
    #[cfg(target_os = "macos")]
    {
        let mut ioreg = Command::new("/usr/sbin/ioreg");
        ioreg.args(["-r", "-l", "-w0", "-c", "IOUSBHostDevice"]);
        mac_sapp_ports(&PORTS, serial_devices(), &mut ioreg, std::time::Duration::from_secs(10))
    }
    #[cfg(not(any(windows, target_os = "macos")))]
    {
        let mut ports = Vec::new();
        #[cfg(target_os = "linux")]
        {
            for (dir, prefix) in [
                ("/dev/serial/by-id", "usb-1209_0001"),
                ("/dev", "ttyACM"),
                ("/dev", "ttyUSB"),
            ] {
                if let Ok(entries) = fs::read_dir(dir) {
                    ports.extend(
                        entries
                            .flatten()
                            .filter(|e| e.file_name().to_string_lossy().starts_with(prefix))
                            .map(|e| e.path().display().to_string()),
                    );
                }
                if !ports.is_empty() {
                    break;
                }
            }
        }
        ports.sort();
        Some(ports)
    }
}

/// Whether the app may erase this kind of drive itself.
pub fn can_format(kind: zf_repacker_core::sd::DriveKind) -> bool {
    // A USB drive here is removable media, such as a card in a USB reader. Fixed drives are not.
    use zf_repacker_core::sd::DriveKind;
    cfg!(target_os = "macos") && matches!(kind, DriveKind::SdCard | DriveKind::UsbDrive)
}

/// Open the system's own tool for formatting a drive.
pub fn open_format_tool(path: &Path, format: zf_repacker_core::sd::CardFormat) {
    #[cfg(target_os = "macos")]
    {
        let _ = (path, format);
        let _ = Command::new("open").args(["-a", "Disk Utility"]).spawn();
    }
    #[cfg(windows)]
    {
        #[link(name = "shell32")]
        extern "system" {
            fn SHFormatDrive(hwnd: isize, drive: u32, id: u32, options: u32) -> u32;
            fn ShellExecuteW(
                hwnd: isize, verb: *const u16, file: *const u16, args: *const u16, dir: *const u16, show: i32,
            ) -> isize;
        }
        #[link(name = "user32")]
        extern "system" {
            fn GetForegroundWindow() -> isize;
        }
        // The Windows format window keeps the partition table. Only Disk Management changes it.
        if format == zf_repacker_core::sd::CardFormat::Gpt {
            // It needs administrator rights. Only the shell asks for them, `Command` fails.
            let file: Vec<u16> = "diskmgmt.msc\0".encode_utf16().collect();
            let none = std::ptr::null();
            // SAFETY: `file` ends with a zero and lives until the call returns.
            unsafe { ShellExecuteW(GetForegroundWindow(), none, file.as_ptr(), none, none, 1) };
            return;
        }
        use std::path::{Component, Prefix};
        let Some(Component::Prefix(prefix)) = path.components().next() else {
            return;
        };
        let letter = match prefix.kind() {
            Prefix::Disk(letter) | Prefix::VerbatimDisk(letter) => letter,
            // A card without a readable format, such as `\\.\E:`.
            Prefix::DeviceNS(name) if name.len() == 2 => name.as_encoded_bytes()[0],
            _ => return,
        };
        // Never a built-in drive, whatever the page has offered.
        if !zf_repacker_core::sd::may_format(char::from(letter)) {
            return;
        }
        let drive = u32::from(letter.to_ascii_uppercase() - b'A');
        // SAFETY: both calls take plain values. The owner is this app's window.
        let owner = unsafe { GetForegroundWindow() };
        // The Windows dialog is modal, so it gets its own thread. It asks again
        // before it erases anything. 0xFFFF selects the default format.
        std::thread::spawn(move || unsafe { SHFormatDrive(owner, drive, 0xFFFF, 0) });
    }
    #[cfg(not(any(target_os = "macos", windows)))]
    {
        let _ = format;
        reveal(path);
    }
}

#[cfg(test)]
mod folder_tests {
    use super::*;
    use zf_repacker_core::sd::{DetectedVolume, DriveKind};

    #[test]
    fn only_the_camera_counts_as_a_port() {
        let device = |bar: &str, vendor, product, port: &str| {
            format!(
                "{bar}+-o Device@1  <class IOUSBHostDevice>\n{bar}  | {{\n{bar}  |   \"idProduct\" = {product}\n{bar}  |   \"idVendor\" = {vendor}\n{bar}  | }}\n\
                 {bar}  +-o AppleUSBACMData  <class AppleUSBACMData>\n{bar}    +-o IOSerialBSDClient  <class IOSerialBSDClient>\n{bar}        {{\n{bar}          \"IOCalloutDevice\" = \"{port}\"\n{bar}        }}\n"
            )
        };
        let camera = device("  | ", 0x1209, 1, "/dev/cu.usbmodem2");
        let other = device("  | ", 0x2341, 1, "/dev/cu.usbmodem1");
        let hub = "+-o Hub@1  <class IOUSBHostDevice>\n  | {\n  |   \"idVendor\" = 4617\n  |   \"idProduct\" = 1\n  | }\n";
        for (text, ports) in [
            (camera.clone(), 1),
            (format!("{camera}{other}"), 1),
            (format!("{hub}{other}{camera}"), 1),
            (other.clone(), 0),
            (String::new(), 0),
        ] {
            let found = super::sapp_ports_of_ioreg(&text);
            assert_eq!(found, vec!["/dev/cu.usbmodem2"; ports], "{text}");
        }
    }

    /// A stand-in for `ioreg` that hangs gives no answer and does not count as "no port".
    #[test]
    #[cfg(unix)]
    fn a_hanging_ioreg_is_stopped_and_says_nothing() {
        let memory = std::sync::Mutex::new(PortMemory::default());
        let port = "/dev/cu.usbmodem2".to_owned();
        let ask_within = |script: &str, limit: u64| {
            let mut command = Command::new("/bin/sh");
            command.args(["-c", script]);
            let limit = std::time::Duration::from_millis(limit);
            mac_sapp_ports(&memory, vec![port.clone()], &mut command, limit)
        };
        let ask = |script: &str| ask_within(script, 500);
        let started = std::time::Instant::now();
        for _ in 0..12 {
            assert_eq!(ask("exec sleep 30"), None);
            if started.elapsed().as_secs() > 2 {
                break;
            }
        }
        assert!(started.elapsed().as_secs() < 10, "{:?}", started.elapsed());
        assert_eq!(memory.lock().unwrap().answers, 0);
        let camera = format!(
            "printf '%s\\n' '+-o Device' '  \"idVendor\" = 4617' '  \"idProduct\" = 1' '  \"IOCalloutDevice\" = \"{port}\"'"
        );
        // An answer gets time enough on a busy computer too.
        assert_eq!(ask_within(&camera, 20_000), Some(vec![port.clone()]));
        // Known now, so the system is not asked again.
        assert_eq!(ask("exec sleep 30"), Some(vec![port.clone()]));
    }

    /// The system lists the activity of this process only while the guard lives.
    #[test]
    #[cfg(target_os = "macos")]
    fn a_job_keeps_the_mac_at_work() {
        let held = || {
            let out = Command::new("/usr/bin/pmset").args(["-g", "assertions"]).output().unwrap();
            let owner = format!("pid {}(", std::process::id());
            String::from_utf8_lossy(&out.stdout)
                .lines()
                .any(|l| l.contains(&owner) && l.contains("Guard test"))
        };
        std::thread::spawn(move || {
            for _ in 0..3 {
                // Its own reason: other tests run jobs at the same time.
                let guard = AwakeGuard::because(c"Guard test");
                assert!(held());
                drop(guard);
                let gone = (0..50).any(|_| {
                    std::thread::sleep(std::time::Duration::from_millis(100));
                    !held()
                });
                assert!(gone);
            }
        })
        .join()
        .unwrap();
    }

    #[test]
    fn only_a_writable_folder_of_the_user_is_accepted() {
        let home = std::env::home_dir().unwrap();
        assert!(is_system_folder(Path::new("/")));
        #[cfg(not(windows))]
        for path in ["/Library/x", "/System", "/private/tmp/x", "/Applications/Zf.app/Contents"] {
            assert!(is_system_folder(Path::new(path)), "{path}");
        }
        #[cfg(target_os = "macos")]
        assert!(is_system_folder(&home.join("Library/Application Support/x")));
        assert!(is_system_folder(&home.join("Desktop/Zf.app/Contents")) || cfg!(windows));
        assert!(!is_system_folder(&home.join("Documents/Zf")));
        assert!(!is_system_folder(Path::new("/Volumes/SSD/Zf")));
        assert!(folder_problem(&home.join("missing-zf-folder"), &[], false).is_some());
        // A folder on a card would be erased when the card is formatted.
        let dir = tempfile::tempdir_in(std::env::current_dir().unwrap()).unwrap();
        assert_eq!(folder_problem(dir.path(), &[], false), None);
        let card = DetectedVolume {
            name: "Card".into(),
            drive_name: String::new(),
            capacity_bytes: 0,
            capacity_display: String::new(),
            drive_type: DriveKind::SdCard,
            protocol: String::new(),
            path: dir.path().into(),
            is_nikon_hint: false,
            mount_id: None,
        };
        assert!(folder_problem(dir.path(), std::slice::from_ref(&card), false).unwrap().contains("memory card"));
        assert_eq!(fs::read_dir(dir.path()).unwrap().count(), 0);
        // On Windows a card is the root of a drive. It is still a card, not a system folder.
        let root = dir.path().ancestors().last().unwrap();
        assert!(folder_problem(root, &[], false).unwrap().contains("system folder"));
        let card = DetectedVolume { path: root.into(), ..card };
        assert!(folder_problem(root, &[card], false).unwrap().contains("memory card"));
    }

    #[test]
    #[cfg(windows)]
    fn explorer_gets_a_folder_with_a_comma_in_one_piece() {
        let dir = tempfile::tempdir().unwrap();
        let folder = dir.path().join("Zf,備份 1");
        fs::create_dir(&folder).unwrap();
        let long = folder.canonicalize().unwrap();
        assert_eq!(explorer_arguments(&long), format!("\"{}\"", normalize_explorer_path(&long)));
        assert!(!explorer_arguments(&long).contains(r"\\?\"));
        assert_eq!(explorer_arguments(Path::new(r"C:\")), r"C:\");
        let file = folder.join("a,b.bin");
        fs::write(&file, b"").unwrap();
        assert_eq!(explorer_arguments(&file), format!("/select,\"{}\"", file.display()));
    }

    /// Python follows TZ on Windows, `local_parts` does not. The names of the backup folders come from Python.
    #[cfg(windows)]
    #[test]
    fn the_helper_uses_the_time_zone_of_windows() {
        let command = python_command(Path::new("python.exe"));
        assert!(command.get_envs().any(|(name, value)| name == "TZ" && value.is_none()));
    }

    /// The port can be typed by hand, so any text can arrive here on the way to it.
    #[test]
    fn a_typed_port_never_stops_the_app() {
        for text in ["", "CO", "a端口", "端", "abé端"] {
            assert_eq!(normalize_tty(text), text);
        }
        #[cfg(windows)]
        assert_eq!(normalize_tty(r" \\.\com10 "), "COM10");
    }
}
