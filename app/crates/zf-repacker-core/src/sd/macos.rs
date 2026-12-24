use super::boot_card::PartitionTable;
use super::*;
use std::cell::Cell;
use std::time::{Duration, Instant};

/// The read-only `diskutil` calls of one question. A hung drive keeps `diskutil`
/// from ending, so each call and all of them together have a time limit. The calls
/// that change a card never come through here: cutting one off can ruin the card.
struct Diskutil<'a> {
    program: &'a Path,
    limit: Duration,
    end: Instant,
    /// A call was cut off. No more are made and what was read so far is not complete.
    hung: Cell<bool>,
}

impl<'a> Diskutil<'a> {
    fn new() -> Self {
        Self::of(Path::new("/usr/sbin/diskutil"), Duration::from_secs(10), Duration::from_secs(20))
    }

    fn of(program: &'a Path, limit: Duration, all: Duration) -> Self {
        Self { program, limit, end: Instant::now() + all, hung: Cell::new(false) }
    }

    fn read(&self, args: &[&str]) -> Option<String> {
        let limit = self.limit.min(self.end.saturating_duration_since(Instant::now()));
        if self.hung.get() || limit.is_zero() {
            self.hung.set(true);
            return None;
        }
        let mut command = std::process::Command::new(self.program);
        match output_within(command.args(args), limit) {
            Ok(Some(out)) if out.status.success() => Some(String::from_utf8_lossy(&out.stdout).into_owned()),
            Ok(None) => {
                self.hung.set(true);
                None
            }
            _ => None,
        }
    }

    fn info(&self, target: &str) -> Option<String> {
        self.read(&["info", target])
    }
}

/// File system type per mount point from `/sbin/mount`.
fn macos_mount_table() -> std::collections::HashMap<PathBuf, String> {
    let mut map = std::collections::HashMap::new();
    let Ok(out) = std::process::Command::new("/sbin/mount").output() else {
        return map;
    };
    let text = String::from_utf8_lossy(&out.stdout);
    for line in text.lines() {
        // Format: `<dev> on <mount_point> (<fstype>, <opt1>, <opt2>, ...)`
        let Some((_, rest)) = line.split_once(" on ") else {
            continue;
        };
        let Some((mp_str, opts_raw)) = rest.rsplit_once(" (") else {
            continue;
        };
        let opts_clean = opts_raw.trim_end_matches(')');
        let fstype = opts_clean.split(',').next().unwrap_or_default();
        map.insert(
            PathBuf::from(mp_str.trim()),
            fstype.trim().to_ascii_lowercase(),
        );
    }
    map
}

struct MacDiskUtilInfo {
    drive_name: String,
    protocol: String,
    capacity_bytes: u64,
    removable: bool,
    solid_state: Option<bool>,
    virtual_disk: bool,
    optical: bool,
    /// Whole disks this volume lives on, for example `disk3` and `disk0`.
    disks: Vec<String>,
}

/// `disk0s2` or `/dev/disk0s2` -> `disk0`.
fn whole_disk(device: &str) -> Option<String> {
    let rest = device.trim().trim_start_matches("/dev/").strip_prefix("disk")?;
    let digits: String = rest.chars().take_while(char::is_ascii_digit).collect();
    (!digits.is_empty()).then(|| format!("disk{digits}"))
}

fn disks_of(info: &str) -> Vec<String> {
    info.lines()
        .filter_map(|l| l.split_once(':'))
        .filter(|(k, _)| matches!(k.trim(), "Part of Whole" | "APFS Physical Store"))
        .filter_map(|(_, v)| whole_disk(v))
        .collect()
}

/// Every mounted drive counts, except media that can never be a camera card:
/// the disk macOS runs from, optical discs, floppy disks, network shares and
/// disk images.
fn is_drive(fstype: &str, info: Option<&MacDiskUtilInfo>, boot: &[String]) -> bool {
    if matches!(
        fstype,
        "autofs" | "devfs" | "cd9660" | "udf" | "cddafs" | "smbfs" | "nfs" | "afpfs" | "webdav" | "ftp"
    ) {
        return false;
    }
    info.is_none_or(|i| {
        !i.virtual_disk
            && !i.protocol.eq_ignore_ascii_case("disk image")
            && !i.optical
            && !(i.capacity_bytes > 0 && i.capacity_bytes < SMALLEST_DRIVE)
            && !i.disks.iter().any(|d| boot.contains(d))
    })
}

fn parse_diskutil_bytes(line: &str) -> Option<u64> {
    // Example: `124.6 GB (124642263040 Bytes) (exactly ...)`
    let (_, after_paren) = line.split_once('(')?;
    let (num_str, _) = after_paren.split_once(" Bytes)")?;
    num_str.trim().parse::<u64>().ok()
}

fn probe_macos_volume_hardware(diskutil: &Diskutil, mount_path: &Path) -> Option<MacDiskUtilInfo> {
    let text = diskutil.info(&mount_path.to_string_lossy())?;
    let mut part_of_whole = String::new();
    let mut media_name = String::new();
    let mut protocol = String::new();
    let mut capacity = capacity_of(&text);
    let mut removable = false;
    let mut solid_state: Option<bool> = None;
    let mut virtual_disk = false;
    let mut optical = false;

    for raw_line in text.lines() {
        let Some((k, v)) = raw_line.split_once(':') else {
            continue;
        };
        let key = k.trim();
        let val = v.trim();
        match key {
            "Part of Whole" => part_of_whole = val.to_string(),
            "Device / Media Name" => media_name = val.to_string(),
            "Protocol" => protocol = val.to_string(),
            "Removable Media" => {
                removable =
                    val.eq_ignore_ascii_case("Removable") || val.eq_ignore_ascii_case("Yes");
            }
            "Solid State" => {
                if val.eq_ignore_ascii_case("Yes") {
                    solid_state = Some(true);
                } else if val.eq_ignore_ascii_case("No") {
                    solid_state = Some(false);
                }
            }
            "Virtual" if val.eq_ignore_ascii_case("Yes") => {
                virtual_disk = true;
            }
            "Optical Drive Type" | "Optical Media Type" => optical = true,
            _ => {}
        }
    }

    // Query whole-disk parent (`disk8`, `disk6`, etc.) to get hardware reader / SSD model name
    if !part_of_whole.is_empty() {
        if let Some(whole_text) = diskutil.info(&part_of_whole) {
            for raw_line in whole_text.lines() {
                let Some((k, v)) = raw_line.split_once(':') else {
                    continue;
                };
                let key = k.trim();
                let val = v.trim();
                match key {
                    "Device / Media Name" if !val.is_empty() => {
                        media_name = val.to_string();
                    }
                    "Disk Size" if capacity.is_none() => {
                        capacity = parse_diskutil_bytes(val);
                    }
                    "Solid State" if solid_state.is_none() => {
                        if val.eq_ignore_ascii_case("Yes") {
                            solid_state = Some(true);
                        } else if val.eq_ignore_ascii_case("No") {
                            solid_state = Some(false);
                        }
                    }
                    "Virtual" if val.eq_ignore_ascii_case("Yes") => {
                        virtual_disk = true;
                    }
                    _ => {}
                }
            }
        }
    }

    if media_name.is_empty() {
        media_name = if protocol.is_empty() {
            "External Volume".to_string()
        } else {
            format!("{protocol} Media")
        };
    }

    Some(MacDiskUtilInfo {
        drive_name: media_name,
        protocol,
        capacity_bytes: capacity.unwrap_or(0),
        removable,
        solid_state,
        virtual_disk,
        optical,
        disks: disks_of(&text),
    })
}

/// Nothing when a drive did not answer in time, not that there is no drive.
pub(super) fn volumes() -> Option<Vec<DetectedVolume>> {
    volumes_from(&Diskutil::new())
}

fn volumes_from(diskutil: &Diskutil) -> Option<Vec<DetectedVolume>> {
    let mut found = Vec::new();
    let mount_info = macos_mount_table();
    let boot = disks_of(&diskutil.info("/").unwrap_or_default());
    let volumes_dir = Path::new("/Volumes");
    if let Ok(entries) = fs::read_dir(volumes_dir) {
        for entry in entries.flatten() {
            let name = entry.file_name().to_string_lossy().into_owned();
            if name.starts_with('.') {
                continue;
            }
            let lower = name.to_ascii_lowercase();
            if matches!(
                lower.as_str(),
                "macintosh hd"
                    | "macintosh hd - data"
                    | "recovery"
                    | "preboot"
                    | "vm"
                    | "update"
                    | "com.apple.timemachine.localsnapshots"
            ) || lower.contains("timemachine")
            {
                continue;
            }
            let path = entry.path();
            if let Ok(target) = fs::read_link(&path) {
                if target == Path::new("/") {
                    continue;
                }
            }
            // macOS sometimes leaves an empty folder behind when a drive is pulled out.
            use std::os::unix::fs::MetadataExt;
            let device = |p: &Path| fs::metadata(p).map(|m| m.dev()).ok();
            if !path.is_dir() || device(&path) == device(volumes_dir) {
                continue;
            }
            let hw = probe_macos_volume_hardware(diskutil, &path);
            let fstype = mount_info.get(&path).map_or("", String::as_str);
            if !is_drive(fstype, hw.as_ref(), &boot) {
                continue;
            }

            let (drive_name, protocol, capacity_bytes, drive_type) = if let Some(info) = hw {
                let proto_low = info.protocol.to_ascii_lowercase();
                let media_low = info.drive_name.to_ascii_lowercase();
                let is_sd_proto = proto_low.contains("secure digital") || proto_low == "sd";
                // A USB reader name alone cannot establish which media is present.
                let kind = if is_sd_proto {
                    DriveKind::SdCard
                } else if info.solid_state == Some(true)
                    || matches!(
                        proto_low.as_str(),
                        "nvme" | "pci-express" | "sata" | "thunderbolt"
                    )
                    || media_low.contains("ssd")
                    || media_low.contains("nvme")
                {
                    DriveKind::ExternalSsd
                } else if proto_low == "usb" && info.removable {
                    DriveKind::UsbDrive
                } else {
                    DriveKind::Other
                };
                (info.drive_name, info.protocol, info.capacity_bytes, kind)
            } else {
                (
                    "External Media".to_string(),
                    "USB".to_string(),
                    0,
                    DriveKind::Other,
                )
            };

            found.push(DetectedVolume {
                mount_id: mount_id(&path),
                is_nikon_hint: camera_hint(&name, &path),
                name,
                drive_name,
                capacity_bytes,
                capacity_display: format_capacity_human(capacity_bytes),
                drive_type,
                protocol,
                path,
            });
        }
    }
    found.extend(unreadable_cards(diskutil, &found, &boot));
    (!diskutil.hung.get()).then_some(found)
}

/// Cards that macOS cannot mount: new, damaged or with an unknown format.
fn unreadable_cards(diskutil: &Diskutil, mounted: &[DetectedVolume], boot: &[String]) -> Vec<DetectedVolume> {
    let Some(list) = diskutil.read(&["list"]) else {
        return Vec::new();
    };
    let used: Vec<String> = mounted
        .iter()
        .filter_map(|v| diskutil.info(&v.path.to_string_lossy()))
        .flat_map(|info| disks_of(&info))
        .collect();
    physical_disks(&list)
        .into_iter()
        .filter(|disk| !used.contains(disk) && !boot.contains(disk))
        .filter_map(|disk| {
            let path = PathBuf::from(format!("/dev/{disk}"));
            let info = probe_macos_volume_hardware(diskutil, &path)?;
            let sd = info.protocol.eq_ignore_ascii_case("secure digital");
            card_disk(&diskutil.info(&disk)?)?;
            (info.capacity_bytes >= SMALLEST_DRIVE).then(|| DetectedVolume {
                mount_id: mount_id(&path),
                is_nikon_hint: false,
                name: disk,
                drive_name: info.drive_name,
                capacity_bytes: info.capacity_bytes,
                capacity_display: format_capacity_human(info.capacity_bytes),
                drive_type: if sd { DriveKind::SdCard } else { DriveKind::UsbDrive },
                protocol: info.protocol,
                path,
            })
        })
        .collect()
}

/// `/dev/disk8 (internal, physical):` -> `disk8`. Disk images and containers are left out.
fn physical_disks(list: &str) -> Vec<String> {
    list.lines()
        .filter(|l| l.starts_with("/dev/disk") && l.contains("physical"))
        .filter_map(whole_disk)
        .collect()
}

/// Nothing when the card did not answer in time.
pub(super) fn layout(root: &Path) -> Option<super::boot_card::Layout> {
    layout_from(&Diskutil::new(), root)
}

fn layout_from(diskutil: &Diskutil, root: &Path) -> Option<super::boot_card::Layout> {
    let volume = diskutil.info(&root.to_string_lossy()).unwrap_or_default();
    let whole = volume
        .lines()
        .filter_map(|l| l.split_once(':'))
        .find(|(k, _)| k.trim() == "Part of Whole")
        .and_then(|(_, disk)| diskutil.info(disk.trim()))
        .unwrap_or_default();
    (!diskutil.hung.get()).then(|| super::boot_card::parse_diskutil(&volume, &whole))
}

/// Whether the drive that holds `dir` is a card. Asked about that drive alone.
pub(super) fn on_card(dir: &Path) -> bool {
    use std::os::unix::fs::MetadataExt;
    let device = |p: &Path| fs::metadata(p).map(|m| m.dev()).ok();
    let own = device(dir);
    let Some(root) = dir.ancestors().take_while(|p| device(p) == own).last() else {
        return false;
    };
    root.join("DCIM").is_dir()
        || Diskutil::new().info(&root.to_string_lossy()).is_some_and(|info| {
            info.lines()
                .filter_map(|l| l.split_once(':'))
                .any(|(k, v)| k.trim() == "Protocol" && v.trim() == "Secure Digital")
        })
}

/// Whether the unreadable card that was chosen is still the one in the reader. Its
/// device name goes to the next card too, so only a new list of the drives can tell.
fn same_unreadable_card(chosen: &DetectedVolume, found: Option<&[DetectedVolume]>) -> bool {
    found.is_some_and(|list| {
        list.iter().any(|v| {
            !v.readable()
                && v.path == chosen.path
                && v.mount_id == chosen.mount_id
                && v.capacity_bytes == chosen.capacity_bytes
        })
    })
}

/// The size of a volume as `diskutil info` tells it, else the size of its disk.
fn capacity_of(info: &str) -> Option<u64> {
    let field = |names: &[&str]| {
        info.lines()
            .filter_map(|l| l.split_once(':'))
            .filter(|(k, _)| names.contains(&k.trim()))
            .find_map(|(_, v)| parse_diskutil_bytes(v))
    };
    field(&["Volume Total Space", "Container Total Space"]).or_else(|| field(&["Disk Size"]))
}

/// Erase a card and give it the wanted layout. Hard drives, SSDs, disk images
/// and the system disk are refused, so a wrong choice can never reach a backup
/// drive. The new layout is read back before the card counts as formatted.
pub fn format_sd_card(volume: &DetectedVolume, format: CardFormat) -> Result<(), String> {
    let changed = || "The card changed. Select it again.".to_string();
    if !volume.still_mounted() {
        return Err(changed());
    }
    let diskutil = Diskutil::new();
    let text = diskutil.info(&volume.path.to_string_lossy()).ok_or_else(changed)?;
    let disk = card_disk(&text).ok_or("The computer does not report this as a memory card.")?;
    if disks_of(&diskutil.info("/").ok_or_else(changed)?).contains(&disk) {
        return Err(changed());
    }
    if volume.readable() {
        if capacity_of(&text).is_some_and(|bytes| bytes != volume.capacity_bytes) {
            return Err(changed());
        }
    } else if !same_unreadable_card(volume, volumes().as_deref()) {
        return Err(changed());
    }
    // The questions above can take some seconds.
    if !volume.still_mounted() {
        return Err(changed());
    }
    erase(&disk, format)
}

/// The whole disk of a volume, only if it can be a memory card: an SD slot, or
/// removable media in a USB reader. Hard drives and SSDs report fixed media.
fn card_disk(volume_info: &str) -> Option<String> {
    let field = |name: &str| {
        volume_info
            .lines()
            .filter_map(|l| l.split_once(':'))
            .find(|(k, _)| k.trim() == name)
            .map(|(_, v)| v.trim())
    };
    // An APFS card reports a virtual container disk. The card itself is the store.
    let disk = match field("APFS Physical Store") {
        Some(store) => whole_disk(store)?,
        None => field("Part of Whole")?.to_owned(),
    };
    let sd_slot = field("Protocol")? == "Secure Digital";
    let reader = field("Protocol")? == "USB"
        && field("Removable Media") == Some("Removable")
        && field("Solid State") != Some("Yes");
    ((sd_slot || reader)
        && field("Virtual") != Some("Yes")
        && whole_disk(&disk).as_ref() == Some(&disk))
    .then_some(disk)
}

fn erase(disk: &str, format: CardFormat) -> Result<(), String> {
    // macOS uses FAT32 at every card size here. "MS-DOS" alone could give FAT16.
    let (fs, scheme) = match format {
        CardFormat::Sapp => ("MS-DOS FAT32", "MBRFormat"),
        CardFormat::Gpt => ("ExFAT", "GPT"),
    };
    let out = std::process::Command::new("/usr/sbin/diskutil")
        .args(["eraseDisk", fs, "NIKON Z F", scheme, disk])
        .output()
        .map_err(|e| e.to_string())?;
    if !out.status.success() {
        let text = [out.stderr, out.stdout].concat();
        let text = String::from_utf8_lossy(&text);
        return Err(text.trim().lines().last().unwrap_or_default().to_owned());
    }
    let diskutil = Diskutil::new();
    let whole = diskutil.info(disk).unwrap_or_default();
    // GPT cards of more than 2 GB get a small system partition first.
    let right = (1..=2).any(|n| {
        let volume = diskutil.info(&format!("{disk}s{n}")).unwrap_or_default();
        has_layout(&super::boot_card::parse_diskutil(&volume, &whole), format)
    });
    if right {
        Ok(())
    } else {
        Err("The card does not have the expected format afterwards.".into())
    }
}

fn has_layout(card: &super::boot_card::Layout, format: CardFormat) -> bool {
    let fs = card.file_system.to_ascii_lowercase();
    match format {
        CardFormat::Sapp => {
            card.table == PartitionTable::Mbr
                && card.first_partition == Some(true)
                && fs.contains("fat32")
        }
        CardFormat::Gpt => card.table == PartitionTable::Gpt && fs.contains("exfat"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_memory_card_can_be_erased() {
        let info = |protocol: &str, whole: &str, virt: &str| {
            format!("   Part of Whole:   {whole}\n   Protocol:   {protocol}\n   Virtual:   {virt}\n")
        };
        assert_eq!(
            card_disk(&info("Secure Digital", "disk8", "No")).as_deref(),
            Some("disk8")
        );
        for (protocol, whole, virt) in [
            ("USB", "disk8", "No"),
            ("Apple Fabric", "disk0", "No"),
            ("Secure Digital", "disk8", "Yes"),
            ("Secure Digital", "disk", "No"),
            ("Secure Digital", "disk8s1", "No"),
            ("Secure Digital", "", "No"),
        ] {
            assert_eq!(card_disk(&info(protocol, whole, virt)), None, "{protocol} {whole}");
        }
        assert_eq!(card_disk(""), None);
        let apfs = "   Part of Whole:   disk12\n   Protocol:   Secure Digital\n   APFS Physical Store:   disk8s2\n";
        assert_eq!(card_disk(apfs).as_deref(), Some("disk8"));
        // USB readers: only removable media, never a hard drive or an SSD.
        let usb = |removable: &str, ssd: &str| {
            format!("   Part of Whole:   disk8\n   Protocol:   USB\n   Removable Media:   {removable}\n   Solid State:   {ssd}\n   Virtual:   No\n")
        };
        assert_eq!(card_disk(&usb("Removable", "Info not available")).as_deref(), Some("disk8"));
        for (removable, ssd) in [("Fixed", "Yes"), ("Fixed", "No"), ("Fixed", "Info not available"), ("Removable", "Yes")] {
            assert_eq!(card_disk(&usb(removable, ssd)), None, "{removable} {ssd}");
        }
        let list = "/dev/disk0 (internal, physical):\n   0: GUID\n/dev/disk3 (synthesized):\n/dev/disk8 (internal, physical):\n/dev/disk20 (disk image):\n";
        assert_eq!(physical_disks(list), ["disk0", "disk8"]);
    }

    #[test]
    fn every_drive_counts_except_system_optical_floppy_network_and_images() {
        let boot = disks_of("   Part of Whole:   disk3\n   APFS Physical Store:   disk0s2\n");
        assert_eq!(boot, ["disk3", "disk0"]);
        let drive = |protocol: &str, disk: &str, bytes: u64| MacDiskUtilInfo {
            drive_name: String::new(),
            protocol: protocol.into(),
            capacity_bytes: bytes,
            removable: false,
            solid_state: None,
            virtual_disk: false,
            optical: false,
            disks: vec![disk.into()],
        };
        const GB: u64 = 1_000_000_000;
        for (fs, protocol) in [
            ("exfat", "Secure Digital"),
            ("msdos", "USB"),
            ("apfs", "USB"),
            ("hfs", "SATA"),
            ("ntfs", "PCI-Express"),
            ("exfat", "Thunderbolt"),
        ] {
            assert!(is_drive(fs, Some(&drive(protocol, "disk8", 64 * GB)), &boot), "{fs} {protocol}");
        }
        assert!(is_drive("exfat", None, &boot));
        assert!(!is_drive("apfs", Some(&drive("Apple Fabric", "disk3", GB)), &boot));
        assert!(!is_drive("msdos", Some(&drive("PCI-Express", "disk0", GB)), &boot));
        assert!(!is_drive("msdos", Some(&drive("USB", "disk8", 1_474_560)), &boot));
        assert!(!is_drive("apfs", Some(&drive("Disk Image", "disk9", GB)), &boot));
        for fs in ["cd9660", "udf", "cddafs", "smbfs", "nfs"] {
            assert!(!is_drive(fs, None, &boot), "{fs}");
        }
        let mut disc = drive("USB", "disk8", 4 * GB);
        disc.optical = true;
        assert!(!is_drive("hfs", Some(&disc), &boot));
    }

    /// A stand-in for `diskutil` that hangs ends the scan and the card check without
    /// an answer. A later question starts over.
    #[test]
    fn a_hanging_diskutil_is_stopped_and_gives_no_answer() {
        use std::os::unix::fs::PermissionsExt;
        let dir = std::env::temp_dir().join(format!("zf-diskutil-test-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let script = |name: &str, body: &str| {
            let path = dir.join(name);
            fs::write(&path, format!("#!/bin/sh\n{body}\n")).unwrap();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o755)).unwrap();
            path
        };
        let hangs = script("hangs", "exec sleep 30");
        let short = Duration::from_millis(500);
        let long = Duration::from_secs(20);
        let started = Instant::now();
        let asked = Diskutil::of(&hangs, short, Duration::from_secs(5));
        assert!(volumes_from(&asked).is_none());
        assert!(layout_from(&Diskutil::of(&hangs, short, short), &dir).is_none());
        // The limit for all calls together also holds.
        assert!(Diskutil::of(&hangs, Duration::from_secs(30), short).info("/").is_none());
        assert!(started.elapsed() < Duration::from_secs(10), "{:?}", started.elapsed());
        let answers = script("answers", "echo ok");
        let asked = Diskutil::of(&answers, long, long);
        assert_eq!(asked.info("/").as_deref(), Some("ok\n"));
        // More than a pipe holds.
        let big = script("big", "head -c 1000000 /dev/zero");
        let asked = Diskutil::of(&big, long, long);
        assert_eq!(asked.read(&["list"]).map(|t| t.len()), Some(1_000_000));
        assert!(!asked.hung.get());
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn an_unreadable_card_is_only_erased_while_it_is_still_listed() {
        let card = |path: &str, bytes: u64, mount_id: u64| DetectedVolume {
            name: String::new(),
            drive_name: String::new(),
            capacity_bytes: bytes,
            capacity_display: String::new(),
            drive_type: DriveKind::SdCard,
            protocol: String::new(),
            path: path.into(),
            is_nikon_hint: false,
            mount_id: Some(mount_id),
        };
        let chosen = card("/dev/disk8", 64, 7);
        assert!(same_unreadable_card(&chosen, Some(std::slice::from_ref(&chosen))));
        for other in [
            card("/dev/disk8", 128, 7),
            card("/dev/disk8", 64, 8),
            card("/dev/disk9", 64, 7),
            card("/Volumes/NIKON Z F", 64, 7),
        ] {
            assert!(!same_unreadable_card(&chosen, Some(&[other])));
        }
        assert!(!same_unreadable_card(&chosen, Some(&[])));
        assert!(!same_unreadable_card(&chosen, None));
        let info = "   Disk Size:   64.0 GB (64000000000 Bytes)\n   Volume Total Space:   63.9 GB (63900000000 Bytes)\n";
        assert_eq!(capacity_of(info), Some(63_900_000_000));
        assert_eq!(capacity_of("   Disk Size:   1 KB (1000 Bytes)\n"), Some(1000));
        assert_eq!(capacity_of(""), None);
    }

    #[test]
    #[ignore = "read-only: prints the drives of this Mac"]
    fn list_drives() {
        for v in volumes().expect("a drive did not answer") {
            println!("{} | {} | {} | {:?} | {}", v.name, v.drive_name, v.capacity_display, v.drive_type, v.protocol);
        }
    }

    #[test]
    fn a_format_only_counts_with_the_right_layout() {
        let whole = |table: &str| format!("   Content (IOContent):   {table}_partition_scheme\n");
        let card = |slice: u8, fs: &str, table: &str| {
            let volume = format!("   Device Identifier:   disk8s{slice}\n   Part of Whole:   disk8\n   File System Personality:   {fs}\n");
            super::super::boot_card::parse_diskutil(&volume, &whole(table))
        };
        let fat32 = card(1, "MS-DOS FAT32", "FDisk");
        assert!(has_layout(&fat32, CardFormat::Sapp) && !has_layout(&fat32, CardFormat::Gpt));
        let gpt = card(2, "ExFAT", "GUID");
        assert!(has_layout(&gpt, CardFormat::Gpt) && !has_layout(&gpt, CardFormat::Sapp));
        for (slice, fs, table) in [
            (1, "MS-DOS FAT16", "FDisk"),
            (1, "ExFAT", "FDisk"),
            (2, "MS-DOS FAT32", "FDisk"),
            (1, "MS-DOS FAT32", "GUID"),
            (1, "", ""),
        ] {
            let card = card(slice, fs, table);
            assert!(!has_layout(&card, CardFormat::Sapp), "{slice} {fs} {table}");
            assert!(!has_layout(&card, CardFormat::Gpt), "{slice} {fs} {table}");
        }
    }

    #[test]
    #[ignore = "set ZF_TEST_IMAGE to the file of an attached throwaway disk image"]
    fn a_throwaway_image_gets_both_layouts() {
        let image = std::env::var("ZF_TEST_IMAGE").unwrap();
        // The disk is looked up from the image file, so no real drive can be named.
        let out = std::process::Command::new("/usr/bin/hdiutil").arg("info").output().unwrap();
        let text = String::from_utf8_lossy(&out.stdout).into_owned();
        let part = text.split("image-path").find(|p| p.lines().next().unwrap().trim_end().ends_with(&image)).unwrap();
        let disk = part
            .lines()
            .filter_map(|l| l.strip_prefix("/dev/"))
            .map(|l| l.split_whitespace().next().unwrap().to_owned())
            .find(|d| whole_disk(d).as_ref() == Some(d))
            .unwrap();
        assert!(Diskutil::new().info(&disk).unwrap().contains("Disk Image"));
        let last = match std::env::var("ZF_TEST_LAST").as_deref() {
            Ok("gpt") => [CardFormat::Sapp, CardFormat::Gpt],
            _ => [CardFormat::Gpt, CardFormat::Sapp],
        };
        for format in last {
            erase(&disk, format).unwrap();
        }
    }
}
