use std::fs;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};
use zf_repacker_core::crypto::KeyMaterialMode;
use zf_repacker_core::modlib::AfModelSelection;

pub const SETTINGS_FILE: &str = "app-settings.json";

/// Non-secret file paths and choices, saved as `app-settings.json` in the folder the user chose.
/// Nothing is saved in a system folder or in a user profile.
///
/// STRICT SECURITY INVARIANT:
/// Only file paths, non-secret mod bank / AF slot choices, and UI preferences are persisted here.
/// Zero AES keys, CTR IVs, K8 digest suffixes, XOR keystreams, or firmware bytes are ever stored.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct UserPrefs {
    #[serde(with = "user_path")]
    pub stock_path: String,
    pub key_mode: KeyMaterialMode,
    #[serde(with = "user_path")]
    pub stream_path: String,
    #[serde(with = "user_path")]
    pub k8_path: String,
    #[serde(with = "user_path")]
    pub key_json_path: String,
    pub dark_mode: bool,
    pub language: String,
    pub selected_optional_banks: Option<Vec<String>>,
    pub known_optional_banks: Option<Vec<String>>,
    pub af_selection: Option<AfModelSelection>,
    /// Off unless the user turned it on. A new version never turns it on.
    pub wifi_region_on: bool,
    pub wifi_region: Option<String>,
    pub mod_target_version: Option<String>,
    pub reduce_motion: bool,
    /// The folder this file was read from. It is never written into the file.
    #[serde(skip)]
    pub sapp_backup_dir: String,
    #[serde(with = "user_path")]
    pub sapp_stock_eg_path: String,
    pub sapp_eg_version: Option<String>,
}

impl Default for UserPrefs {
    fn default() -> Self {
        Self {
            stock_path: String::new(),
            key_mode: KeyMaterialMode::KeyJson,
            stream_path: String::new(),
            k8_path: String::new(),
            key_json_path: String::new(),
            dark_mode: false,
            language: "en-US".into(),
            selected_optional_banks: None,
            known_optional_banks: None,
            af_selection: None,
            wifi_region_on: false,
            wifi_region: None,
            mod_target_version: None,
            reduce_motion: false,
            sapp_backup_dir: String::new(),
            sapp_stock_eg_path: String::new(),
            sapp_eg_version: None,
        }
    }
}

/// Store paths under this account relative to its home, leaving other volumes alone.
pub fn portable_path(path: &Path) -> String {
    if let Some(home) = std::env::home_dir() {
        if let Ok(rest) = path.strip_prefix(home) {
            if rest.as_os_str().is_empty() {
                return "~".into();
            }
            let tail = rest.to_string_lossy();
            #[cfg(windows)]
            let tail = tail.replace('\\', "/");
            return format!("~/{tail}");
        }
    }
    path.display().to_string()
}

pub fn expand_tilde_path(raw: &str) -> PathBuf {
    let path = Path::new(raw.trim());
    if let Ok(rest) = path.strip_prefix("~") {
        if let Some(home) = std::env::home_dir() {
            #[cfg(windows)]
            {
                let mut out = home;
                for part in rest.components() {
                    out.push(part);
                }
                return out;
            }
            #[cfg(not(windows))]
            return home.join(rest);
        }
    }
    path.into()
}

mod user_path {
    use super::*;
    use serde::{Deserializer, Serializer};

    pub fn serialize<S: Serializer>(value: &str, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&portable_path(Path::new(value)))
    }

    pub fn deserialize<'de, D: Deserializer<'de>>(deserializer: D) -> Result<String, D::Error> {
        let value = String::deserialize(deserializer)?;
        Ok(expand_tilde_path(&value).display().to_string())
    }
}

/// Read the settings of a folder. A missing or damaged file means a fresh start.
pub fn load_prefs(folder: &Path) -> Option<UserPrefs> {
    serde_json::from_slice(&fs::read(folder.join(SETTINGS_FILE)).ok()?).ok()
}

pub fn save_prefs(folder: &Path, prefs: &UserPrefs) -> std::io::Result<()> {
    let mut json = serde_json::to_string_pretty(prefs)?;
    json.push('\n');
    save_text(folder, SETTINGS_FILE, &json)
}

/// Replace the file in one step. A failure keeps the old one.
pub fn save_text(folder: &Path, name: &str, text: &str) -> std::io::Result<()> {
    use std::io::Write;
    // Windows renames a file with a path over 260 characters only in this form.
    let folder = &folder.canonicalize()?;
    let mut temp = tempfile::Builder::new()
        .prefix(crate::platform::TEMP_PREFIX)
        .tempfile_in(folder)?;
    temp.write_all(text.as_bytes())?;
    temp.as_file().sync_all()?;
    let path = folder.join(name);
    // Windows does not replace a write-protected file.
    #[cfg(windows)]
    if let Ok(mut rights) = std::fs::metadata(&path).map(|m| m.permissions()) {
        if rights.readonly() {
            #[allow(clippy::permissions_set_readonly_false)] // on Windows only the attribute of this file
            rights.set_readonly(false);
            std::fs::set_permissions(&path, rights)?;
        }
    }
    temp.persist(path)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn settings_stay_in_the_chosen_folder() {
        let folder = tempfile::tempdir().unwrap();
        assert!(load_prefs(folder.path()).is_none());
        let home = std::env::home_dir().unwrap();
        let stock = home.join("Documents").join("Camera 記録").join("Z_f_0301.bin");
        let external = home.with_file_name("different-account").join("key.json");
        let prefs = UserPrefs {
            stock_path: stock.display().to_string(),
            key_json_path: external.display().to_string(),
            language: "ja-JP".into(),
            sapp_backup_dir: folder.path().display().to_string(),
            ..Default::default()
        };
        for _ in 0..2 {
            save_prefs(folder.path(), &prefs).unwrap();
        }
        let files: Vec<_> = fs::read_dir(folder.path()).unwrap().flatten().collect();
        assert_eq!(files.len(), 1);
        let data: serde_json::Value =
            serde_json::from_slice(&fs::read(folder.path().join(SETTINGS_FILE)).unwrap()).unwrap();
        assert_eq!(data["stock_path"], "~/Documents/Camera 記録/Z_f_0301.bin");
        assert!(data.get("sapp_backup_dir").is_none());
        // Writing every block is chosen for one write. A setting from an earlier version is ignored.
        assert!(data.get("sapp_full_flash").is_none());
        let mut old = data.clone();
        old["sapp_full_flash"] = true.into();
        fs::write(folder.path().join(SETTINGS_FILE), old.to_string()).unwrap();
        let loaded = load_prefs(folder.path()).unwrap();
        assert_eq!(Path::new(&loaded.stock_path), stock);
        assert_eq!(Path::new(&loaded.key_json_path), external);
        assert_eq!(loaded.language, "ja-JP");
        assert_eq!(expand_tilde_path("~other/file"), Path::new("~other/file"));
        assert_eq!(expand_tilde_path("~//Documents"), home.join("Documents"));
        // The folder dialog of Windows allows up to 247 characters, the settings file then has more than 260.
        let mut deep = folder.path().to_path_buf();
        while deep.as_os_str().len() < 270 {
            deep.push("a folder with a long name");
        }
        fs::create_dir_all(&deep).unwrap();
        save_prefs(&deep, &prefs).unwrap();
        assert_eq!(load_prefs(&deep).unwrap().language, "ja-JP");
        fs::write(folder.path().join(SETTINGS_FILE), b"{").unwrap();
        assert!(load_prefs(folder.path()).is_none());
    }

    #[test]
    fn prefs_roundtrip_contains_only_paths_and_non_secret_selections() {
        let mut af = AfModelSelection::default_recommended();
        af.set("bird", "v3_cal");
        let p = UserPrefs {
            stock_path: "/example/Z_f_0301.bin".into(),
            key_mode: KeyMaterialMode::KeyJson,
            key_json_path: "/example/zf-c301-key.json".into(),
            selected_optional_banks: Some(vec![
                "photo-shooting".into(),
                "video-log".into(),
                "af-models".into(),
            ]),
            af_selection: Some(af),
            mod_target_version: Some("03.01.02".into()),
            ..Default::default()
        };
        let json = serde_json::to_string(&p).unwrap();
        assert!(!json.contains("aes_key"));
        assert!(!json.contains("ctr_iv"));
        assert!(!json.contains("digest_suffix"));
        let decoded: UserPrefs = serde_json::from_str(&json).unwrap();
        assert_eq!(decoded.stock_path, "/example/Z_f_0301.bin");
        assert_eq!(decoded.key_mode, KeyMaterialMode::KeyJson);
        assert_eq!(
            decoded.selected_optional_banks.as_deref(),
            Some(
                &[
                    "photo-shooting".to_string(),
                    "video-log".to_string(),
                    "af-models".to_string(),
                ][..]
            )
        );
        assert_eq!(
            decoded.af_selection.as_ref().unwrap().variant_for("bird"),
            "v3_cal"
        );
    }
}
