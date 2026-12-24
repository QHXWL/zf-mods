use super::*;

pub(super) fn volumes() -> Vec<DetectedVolume> {
    let mut found = Vec::new();
    let mut roots: Vec<PathBuf> = vec![PathBuf::from("/mnt")];
    if let Ok(user) = std::env::var("USER") {
        roots.push(PathBuf::from("/media").join(&user));
        roots.push(PathBuf::from("/run/media").join(&user));
    }
    for root in roots {
        if let Ok(entries) = fs::read_dir(&root) {
            for entry in entries.flatten() {
                let path = entry.path();
                if !path.is_dir() {
                    continue;
                }
                let name = entry.file_name().to_string_lossy().into_owned();
                if name.starts_with('.') {
                    continue;
                }
                let upper = name.to_ascii_uppercase();
                let is_nikon_hint =
                    upper.contains("NIKON") || upper.contains("ZF") || path.join("DCIM").is_dir();
                found.push(DetectedVolume {
                    mount_id: mount_id(&path),
                    name,
                    drive_name: "Removable Volume".to_string(),
                    capacity_bytes: 0,
                    capacity_display: "Unknown Size".to_string(),
                    drive_type: if is_nikon_hint {
                        DriveKind::SdCard
                    } else {
                        DriveKind::UsbDrive
                    },
                    protocol: "Storage".to_string(),
                    path,
                    is_nikon_hint,
                });
            }
        }
    }

    found
}
