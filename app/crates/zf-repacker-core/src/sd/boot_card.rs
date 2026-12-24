//! Read-only check of a card before SAPPLED.BIN is copied to it.
//!
//! The camera starts SAPP from the first partition of a card with an MBR
//! partition table and a FAT32 or exFAT file system. With any other layout it
//! starts normally and shows no message, so the app has to say so beforehand.
use std::path::Path;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum PartitionTable {
    Mbr,
    Gpt,
    /// The file system sits directly on the card without a partition table.
    None,
    #[default]
    Unknown,
}

/// What the operating system reports. Fields stay empty if it reports nothing.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub(super) struct Layout {
    pub table: PartitionTable,
    pub first_partition: Option<bool>,
    pub file_system: String,
    pub read_only: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum CardProblem {
    /// The computer finds no file system it can read.
    Unreadable,
    ReadOnly,
    Gpt,
    NoPartitionTable,
    NotFirstPartition,
    FileSystem(String),
    OtherSapp(String),
}

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct BootCard {
    pub problems: Vec<CardProblem>,
    /// The system did not report the layout, so only the camera can tell.
    pub layout_unknown: bool,
    pub has_photos: bool,
}

pub fn inspect_boot_card(root: &Path) -> BootCard {
    let unreadable = || BootCard {
        problems: vec![CardProblem::Unreadable],
        ..Default::default()
    };
    if !root.is_dir() {
        return unreadable();
    }
    #[cfg(target_os = "macos")]
    let Some(layout) = super::macos::layout(root) else {
        return unreadable();
    };
    #[cfg(windows)]
    let layout = super::windows::layout(root);
    #[cfg(not(any(target_os = "macos", windows)))]
    let layout = Layout::default();
    check(root, &layout)
}

fn check(root: &Path, layout: &Layout) -> BootCard {
    let mut problems = Vec::new();
    if layout.read_only {
        problems.push(CardProblem::ReadOnly);
    }
    match layout.table {
        PartitionTable::Gpt => problems.push(CardProblem::Gpt),
        PartitionTable::None => problems.push(CardProblem::NoPartitionTable),
        PartitionTable::Mbr if layout.first_partition == Some(false) => {
            problems.push(CardProblem::NotFirstPartition)
        }
        _ => {}
    }
    let fs = layout.file_system.to_ascii_lowercase();
    if !fs.is_empty() && !fs.contains("exfat") && !fs.contains("fat32") {
        problems.push(CardProblem::FileSystem(layout.file_system.clone()));
    }
    let mut others: Vec<String> = std::fs::read_dir(root)
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .filter(|n| {
            let n = n.to_ascii_uppercase();
            n.starts_with("SAPPLED") && n.ends_with(".BIN") && n != "SAPPLED.BIN"
        })
        .collect();
    others.sort();
    problems.extend(others.into_iter().map(CardProblem::OtherSapp));
    let has_photos = std::fs::read_dir(root.join("DCIM"))
        .into_iter()
        .flatten()
        .flatten()
        .filter(|e| e.path().is_dir())
        .any(|dir| {
            std::fs::read_dir(dir.path())
                .into_iter()
                .flatten()
                .flatten()
                .any(|f| !f.file_name().to_string_lossy().starts_with('.'))
        });
    BootCard {
        problems,
        layout_unknown: layout.table == PartitionTable::Unknown || fs.is_empty(),
        has_photos,
    }
}

/// Parse `diskutil info` for the volume and for the whole disk it belongs to.
#[cfg(any(test, target_os = "macos"))]
pub(super) fn parse_diskutil(volume: &str, whole: &str) -> Layout {
    let field = |text: &str, name: &str| {
        text.lines()
            .filter_map(|l| l.split_once(':'))
            .find(|(k, _)| k.trim() == name)
            .map(|(_, v)| v.trim().to_owned())
            .unwrap_or_default()
    };
    let device = field(volume, "Device Identifier");
    let parent = field(volume, "Part of Whole");
    let slice = device
        .strip_prefix(&parent)
        .and_then(|s| s.strip_prefix('s'))
        .and_then(|s| s.parse::<u32>().ok());
    let table = match field(whole, "Content (IOContent)").as_str() {
        "FDisk_partition_scheme" => PartitionTable::Mbr,
        "GUID_partition_scheme" => PartitionTable::Gpt,
        _ if !device.is_empty() && device == parent => PartitionTable::None,
        _ => PartitionTable::Unknown,
    };
    Layout {
        table,
        first_partition: slice.map(|n| n == 1),
        file_system: field(volume, "File System Personality"),
        read_only: ["Volume Read-Only", "Media Read-Only"]
            .iter()
            .any(|name| field(volume, name).starts_with("Yes")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn volume(device: &str, fs: &str) -> String {
        format!("   Device Identifier:         {device}\n   Part of Whole:             disk8\n   File System Personality:   {fs}\n")
    }

    #[test]
    fn camera_formatted_card_passes_and_other_layouts_are_named() {
        let mbr = "   Content (IOContent):       FDisk_partition_scheme\n";
        let gpt = "   Content (IOContent):       GUID_partition_scheme\n";
        let root = tempfile_dir("layouts");
        let run = |v: &str, w: &str| check(&root, &parse_diskutil(v, w));
        for fs in ["ExFAT", "MS-DOS FAT32"] {
            assert_eq!(run(&volume("disk8s1", fs), mbr), BootCard::default());
        }
        assert_eq!(run(&volume("disk8s2", "ExFAT"), gpt).problems, [CardProblem::Gpt]);
        assert_eq!(
            run(&volume("disk8s2", "ExFAT"), mbr).problems,
            [CardProblem::NotFirstPartition]
        );
        assert_eq!(
            run(&volume("disk8", "ExFAT"), "").problems,
            [CardProblem::NoPartitionTable]
        );
        assert_eq!(
            run(&volume("disk8s1", "MS-DOS FAT16"), mbr).problems,
            [CardProblem::FileSystem("MS-DOS FAT16".into())]
        );
        let locked = volume("disk8s1", "ExFAT") + "   Media Read-Only:   Yes\n";
        assert_eq!(run(&locked, mbr).problems, [CardProblem::ReadOnly]);
        let unknown = run("", "");
        assert!(unknown.problems.is_empty() && unknown.layout_unknown);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn second_sapp_file_and_photos_are_found() {
        let root = tempfile_dir("files");
        for name in ["SAPPLED.BIN", "._SAPPLED.BIN", "sappled-old.bin"] {
            std::fs::write(root.join(name), b"x").unwrap();
        }
        std::fs::create_dir_all(root.join("DCIM/100NZF__")).unwrap();
        let card = check(&root, &Layout::default());
        assert_eq!(card.problems, [CardProblem::OtherSapp("sappled-old.bin".into())]);
        assert!(!card.has_photos); // an empty camera folder is a fresh card
        std::fs::write(root.join("DCIM/100NZF__/NZF_0001.JPG"), b"x").unwrap();
        assert!(check(&root, &Layout::default()).has_photos);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    #[ignore = "read-only: set ZF_TEST_CARD to the mount of a card the camera formatted"]
    fn real_camera_card_passes() {
        let root = std::path::PathBuf::from(std::env::var_os("ZF_TEST_CARD").unwrap());
        let card = inspect_boot_card(&root);
        assert!(card.problems.is_empty() && !card.layout_unknown, "{card:?}");
    }

    fn tempfile_dir(name: &str) -> std::path::PathBuf {
        let dir = std::env::temp_dir().join(format!("zf-boot-card-{name}-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }
}
