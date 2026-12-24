fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        println!("cargo:rerun-if-changed=assets/AppIcon.ico");
        println!("cargo:rerun-if-changed=Cargo.toml");
        winresource::WindowsResource::new()
            .set_icon("assets/AppIcon.ico")
            .set("ProductName", "Zf Firmware Studio")
            .set("FileDescription", "Zf Firmware Repacker")
            .set("OriginalFilename", "ZfFirmwareRepacker.exe")
            .compile()
            .expect("embed Windows taskbar icon and application version");
    }
}
