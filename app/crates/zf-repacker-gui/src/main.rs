#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod app;
#[cfg(target_os = "macos")]
mod memory;
mod motion;
mod platform;
mod prefs;
mod sapp_guard;
mod sapp_runner;
mod theme;
mod views;
mod widgets;

use eframe::egui;

/// Exercise the same resource resolution and child launch as the real GUI.
/// This mode never opens a window, loads preferences or talks to a device.
/// Marks an unpublished build: set ZF_TEST_BUILD while compiling.
pub const TEST_LABEL: &str = if option_env!("ZF_TEST_BUILD").is_some() { " · TEST" } else { "" };

/// The version on screen. The mods inside have not changed since v0.5.5.
pub fn app_version() -> String {
    format!("{}{TEST_LABEL}", zf_repacker_core::modlib::RELEASE)
}

fn check_bundle() -> Result<(), String> {
    let tools = sapp_runner::locate_sapp_bundle()?;
    let mut check = platform::python_command(&tools.python_bin);
    check.arg(&tools.script_path).arg("--help");
    let mut cli = platform::worker_command(&tools.repacker_cli_path);
    cli.args(["mods", "verify"]);
    let mut commands = vec![check, cli];
    if tools.sapp_cli_path.is_file() || cfg!(any(windows, target_os = "macos")) {
        let mut native = platform::worker_command(&tools.sapp_cli_path);
        native.arg("--version");
        commands.push(native);
    }
    #[cfg(windows)]
    {
        let mut serial = platform::python_command(&tools.python_bin);
        serial.args(["-c", "import serial.serialwin32, winreg"]);
        commands.push(serial);
    }
    for mut cmd in commands {
        let status = cmd
            .current_dir(&tools.work_dir)
            .status()
            .map_err(|e| format!("{cmd:?}: {e}"))?;
        if !status.success() {
            return Err(format!("{cmd:?} failed with {status}"));
        }
    }
    Ok(())
}

/// A native frame from the real renderer, without saved paths or connected devices.
/// CI starts each locale in an empty working directory and checks for the PNG.
fn check_window(cc: &eframe::CreationContext<'_>) -> app::RepackerApp {
    let prefs = prefs::UserPrefs {
        language: std::env::args().nth(2).unwrap_or_default(),
        sapp_backup_dir: "./empty-test-backups".into(),
        reduce_motion: true,
        ..Default::default()
    };
    let mut app = app::RepackerApp::from_prefs(cc, prefs, Vec::new(), Vec::new());
    let view = std::env::args().nth(3).unwrap_or_default();
    app.build_fw_custom_eg = view == "custom";
    app.set_tab(match view.as_str() {
        "af" => app::ActiveTab::AfModels,
        "sd" | "custom" => app::ActiveTab::BuildEg,
        "recovery" | "usb" | "snor" | "snor-last" | "caution" => app::ActiveTab::SappFlash,
        v if v.starts_with("usb-") => app::ActiveTab::SappFlash,
        _ => app::ActiveTab::ModStudio,
    });
    app.preview_usb(view.strip_prefix("usb-").unwrap_or(&view));
    // The picture ends this mode. It must not wait for a confirmation.
    let quit = std::env::var_os("ZF_CHECK_QUIT").is_some();
    if quit {
        platform::guard_quit(cc);
    } else {
        app.allow_close = app.close_ask.is_none();
    }
    let holds = app.close_ask.is_some() || quit;
    // A red arrow at one button, for the pictures in the installation guide.
    let arrow = std::env::var("ZF_FRAME_ARROW").unwrap_or_default();
    cc.egui_ctx.on_end_pass(
        "native frame check",
        std::sync::Arc::new(move |ctx| {
            if !arrow.is_empty() {
                let label = arrow.trim_start_matches('^');
                let labels: Vec<_> = label.split('|').map(theme::locale::t).collect();
                widgets::point_at(ctx, &labels, arrow.starts_with('^'));
            }
            let frame = ctx.input(|input| {
                input.events.iter().find_map(|event| match event {
                    egui::Event::Screenshot { image, .. } => Some(image.clone()),
                    _ => None,
                })
            });
            if let Some(image) = frame {
                let file = std::fs::File::create_new("frame.png").expect("new frame output");
                let mut encoder =
                    png::Encoder::new(file, image.width() as u32, image.height() as u32);
                encoder.set_color(png::ColorType::Rgba);
                encoder.set_depth(png::BitDepth::Eight);
                let pixels: Vec<u8> = image.pixels.iter().flat_map(|p| p.to_array()).collect();
                let mut writer = encoder.write_header().expect("PNG header");
                writer.write_image_data(&pixels).expect("PNG pixels");
                writer.finish().expect("PNG end");
                if holds {
                    std::process::exit(0);
                }
                ctx.send_viewport_cmd(egui::ViewportCommand::Close);
            } else {
                #[cfg(target_os = "macos")]
                if quit && ctx.cumulative_pass_nr() == 6 {
                    platform::send_quit();
                }
                // A discarded pass drops its commands, so ask again until the picture arrives.
                if ctx.cumulative_pass_nr() >= if quit { 40 } else { 4 } && ctx.cumulative_pass_nr() % 4 == 0 {
                    ctx.send_viewport_cmd(egui::ViewportCommand::Screenshot(Default::default()));
                }
                ctx.request_repaint();
            }
        }),
    );
    app
}

fn main() -> eframe::Result {
    #[cfg(windows)]
    platform::no_disk_boxes();
    let result = run();
    #[cfg(windows)]
    if let Err(error) = &result {
        // The automatic checks pass an argument. Nobody is there to close a message.
        if std::env::args_os().len() == 1 {
            platform::show_start_error(&error.to_string());
        }
    }
    result
}

fn run() -> eframe::Result {
    if std::env::args_os().nth(1).as_deref() == Some(std::ffi::OsStr::new("--check-bundle")) {
        if let Err(reason) = check_bundle() {
            eprintln!("{reason}");
            std::process::exit(1);
        }
        return Ok(());
    }
    let check =
        std::env::args_os().nth(1).as_deref() == Some(std::ffi::OsStr::new("--check-window"));
    let icon = theme::build_window_icon();
    let (initial_size, min_size) = if check {
        ([1280.0, 900.0], [1024.0, 720.0])
    } else {
        platform::initial_window_sizes()
    };
    #[allow(unused_mut)]
    let mut options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title(format!("Zf Firmware Studio {} — Nikon Zf C 3.01", app_version()))
            .with_inner_size(initial_size)
            .with_min_inner_size(min_size)
            .with_drag_and_drop(true)
            .with_icon(icon),
        ..Default::default()
    };
    #[cfg(windows)]
    {
        let force_warp = std::env::var("ZF_FORCE_WARP")
            .is_ok_and(|v| matches!(v.trim(), "1" | "true" | "TRUE" | "yes" | "YES"));
        let mut setup = eframe::egui_wgpu::WgpuSetupCreateNew::default();
        setup.instance_descriptor.backends =
            wgpu::Backends::from_env().unwrap_or(wgpu::Backends::DX12);
        setup.power_preference =
            wgpu::PowerPreference::from_env().unwrap_or(wgpu::PowerPreference::LowPower);
        setup.native_adapter_selector = Some(std::sync::Arc::new(move |adapters, surface| {
            let rank = |ty: wgpu::DeviceType| -> u8 {
                if force_warp {
                    match ty {
                        wgpu::DeviceType::Cpu => 0,
                        wgpu::DeviceType::IntegratedGpu => 1,
                        wgpu::DeviceType::DiscreteGpu => 2,
                        wgpu::DeviceType::VirtualGpu => 3,
                        wgpu::DeviceType::Other => 4,
                    }
                } else {
                    match ty {
                        wgpu::DeviceType::IntegratedGpu => 0,
                        wgpu::DeviceType::DiscreteGpu => 1,
                        wgpu::DeviceType::VirtualGpu => 2,
                        wgpu::DeviceType::Cpu => 3,
                        wgpu::DeviceType::Other => 4,
                    }
                }
            };
            adapters
                .iter()
                .filter(|a| surface.is_none_or(|s| a.is_surface_supported(s)))
                .min_by_key(|a| rank(a.get_info().device_type))
                .cloned()
                .ok_or_else(|| "No compatible DX12 graphics adapter found.".to_string())
        }));
        // The default reserves blocks of 256 MB, which built-in graphics take from normal memory.
        let describe = setup.device_descriptor.clone();
        setup.device_descriptor = std::sync::Arc::new(move |adapter| wgpu::DeviceDescriptor {
            memory_hints: wgpu::MemoryHints::MemoryUsage,
            ..describe(adapter)
        });
        options.wgpu_options = eframe::egui_wgpu::WgpuConfiguration {
            wgpu_setup: eframe::egui_wgpu::WgpuSetup::CreateNew(setup),
            ..Default::default()
        };
    }
    eframe::run_native(
        "Zf Firmware Studio",
        options,
        Box::new(move |cc| {
            let app = if check {
                check_window(cc)
            } else {
                app::RepackerApp::new(cc)
            };
            Ok(Box::new(app))
        }),
    )
}
