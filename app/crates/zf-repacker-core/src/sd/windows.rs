//! Windows volume discovery. Reading storage properties requests no file access.
use super::{camera_hint, format_capacity_human, DetectedVolume, DriveKind, SMALLEST_DRIVE};
use std::fs::OpenOptions;
use std::hash::{Hash, Hasher};
use std::os::windows::{fs::OpenOptionsExt, io::AsRawHandle};
use std::path::PathBuf;
use std::ptr::null_mut;
use windows_sys::Win32::{
    Foundation::{GetLastError, ERROR_FILE_CORRUPT, ERROR_UNRECOGNIZED_VOLUME},
    Storage::FileSystem::{
        BusTypeMmc, BusTypeSd, BusTypeUsb, GetDiskFreeSpaceExW, GetDriveTypeW, GetLogicalDrives,
        GetVolumeInformationW,
    },
    System::{
        Ioctl::{
            PropertyStandardQuery, StorageDeviceProperty, IOCTL_DISK_GET_PARTITION_INFO_EX,
            IOCTL_STORAGE_QUERY_PROPERTY, PARTITION_INFORMATION_EX, PARTITION_STYLE_GPT,
            PARTITION_STYLE_MBR, STORAGE_DEVICE_DESCRIPTOR, STORAGE_PROPERTY_QUERY,
        },
        SystemServices::FILE_READ_ONLY_VOLUME,
        WindowsProgramming::{DRIVE_FIXED, DRIVE_REMOVABLE},
        IO::DeviceIoControl,
    },
};

/// Bus and serial number of the device behind a drive letter.
fn storage_device(letter: char) -> Option<(i32, Vec<u8>)> {
    let device = OpenOptions::new()
        .access_mode(0)
        .open(format!(r"\\.\{letter}:"))
        .ok()?;
    let query = STORAGE_PROPERTY_QUERY {
        PropertyId: StorageDeviceProperty,
        QueryType: PropertyStandardQuery,
        ..Default::default()
    };
    let mut result = [0u8; 4096];
    let mut size = 0;
    let offset = std::mem::offset_of!(STORAGE_DEVICE_DESCRIPTOR, BusType);
    // SAFETY: the handle is live, the buffers match the supplied lengths,
    // and synchronous IO completes before either buffer leaves scope.
    let ok = unsafe {
        DeviceIoControl(
            device.as_raw_handle(),
            IOCTL_STORAGE_QUERY_PROPERTY,
            std::ptr::from_ref(&query).cast(),
            std::mem::size_of_val(&query) as u32,
            result.as_mut_ptr().cast(),
            result.len() as u32,
            &mut size,
            null_mut(),
        )
    };
    if ok == 0 || (size as usize) < offset + 4 {
        return None;
    }
    let number = |at: usize| Some(u32::from_le_bytes(result.get(at..at + 4)?.try_into().ok()?));
    let serial = match number(std::mem::offset_of!(STORAGE_DEVICE_DESCRIPTOR, SerialNumberOffset))? as usize {
        0 => &[][..],
        at => result.get(at..size as usize).unwrap_or_default().split(|&c| c == 0).next().unwrap_or_default(),
    };
    Some((number(offset)? as i32, serial.to_vec()))
}

/// What a drive is, or nothing for network shares and optical drives. The built-in storage of small PCs
/// can be on the bus of an SD card too, but it is never removable.
fn classify(kind: u32, bus: Option<i32>) -> Option<DriveKind> {
    let sd = bus == Some(BusTypeSd) || bus == Some(BusTypeMmc);
    match kind {
        DRIVE_REMOVABLE if sd => Some(DriveKind::SdCard),
        DRIVE_REMOVABLE => Some(DriveKind::UsbDrive),
        DRIVE_FIXED if bus == Some(BusTypeUsb) => Some(DriveKind::UsbDrive),
        DRIVE_FIXED => Some(DriveKind::Other),
        _ => None,
    }
}

fn drive_type(letter: char) -> u32 {
    let root: Vec<_> = format!("{letter}:\\").encode_utf16().chain([0]).collect();
    // SAFETY: root is a NUL-terminated drive root.
    unsafe { GetDriveTypeW(root.as_ptr()) }
}

/// Only cards and USB drives may be offered to the Windows format window.
pub fn may_format(letter: char) -> bool {
    let bus = storage_device(letter).map(|(bus, _)| bus);
    !is_system_drive(letter)
        && matches!(classify(drive_type(letter), bus), Some(DriveKind::SdCard | DriveKind::UsbDrive))
}

fn volume_info(wide: &[u16]) -> Result<(String, u64, bool), u32> {
    let mut label = [0u16; 261];
    let mut flags = 0;
    let mut serial = 0;
    // SAFETY: both callers supply a terminated root. Output buffers match
    // their stated lengths and all unrequested fields are null.
    let ok = unsafe {
        GetVolumeInformationW(
            wide.as_ptr(),
            label.as_mut_ptr(),
            label.len() as u32,
            &mut serial,
            null_mut(),
            &mut flags,
            null_mut(),
            0,
        )
    };
    if ok == 0 {
        // SAFETY: takes no arguments.
        return Err(unsafe { GetLastError() });
    }
    let name = String::from_utf16_lossy(label.split(|&c| c == 0).next().unwrap_or_default());
    Ok((name, serial.into(), flags & FILE_READ_ONLY_VOLUME != 0))
}

pub(super) fn mount_id(path: &std::path::Path) -> Option<u64> {
    use std::os::windows::ffi::OsStrExt;
    use std::path::{Component, Prefix};
    if let Some(Component::Prefix(prefix)) = path.components().next() {
        if let Prefix::DeviceNS(name) = prefix.kind() {
            let letter = name.to_str()?.chars().next()?;
            let root: Vec<_> = format!("{letter}:\\").encode_utf16().chain([0]).collect();
            let error = volume_info(&root).err()?;
            return unreadable_card(letter, error, storage_device(letter)?)?.mount_id;
        }
    }
    let wide: Vec<_> = path.as_os_str().encode_wide().chain([0]).collect();
    volume_info(&wide).ok().map(|(_, serial, _)| serial)
}

/// A card in the drive whose format Windows does not know, new or damaged.
/// An empty slot and a locked BitLocker drive report other errors.
/// Never a fixed drive: an encrypted hard drive must not look like a card to format.
fn unreadable_card(letter: char, error: u32, (bus, serial): (i32, Vec<u8>)) -> Option<DetectedVolume> {
    if drive_type(letter) != DRIVE_REMOVABLE || !matches!(error, ERROR_UNRECOGNIZED_VOLUME | ERROR_FILE_CORRUPT) {
        return None;
    }
    let part = partition(letter)?;
    let capacity = u64::try_from(part.PartitionLength).ok()?;
    let kind = classify(DRIVE_REMOVABLE, Some(bus))?;
    let sd = kind.is_sd_card();
    // Such a card has no volume number. Some readers give their own serial number for every card. Then only
    // the size tells two cards apart.
    let mut id = std::hash::DefaultHasher::new();
    (capacity, serial).hash(&mut id);
    (capacity >= SMALLEST_DRIVE).then(|| DetectedVolume {
        mount_id: Some(id.finish()),
        is_nikon_hint: false,
        name: format!("{letter}:"),
        drive_name: if sd { "SD" } else { "USB / removable" }.into(),
        capacity_bytes: capacity,
        capacity_display: format_capacity_human(capacity),
        drive_type: kind,
        protocol: if sd { "SD" } else { "Storage" }.into(),
        path: PathBuf::from(format!(r"\\.\{letter}:")),
    })
}

pub(super) fn volumes() -> Vec<DetectedVolume> {
    // SAFETY: GetLogicalDrives takes no arguments and returns a drive bitmask.
    let mounted = unsafe { GetLogicalDrives() };
    let mut found = Vec::new();
    for letter in 'A'..='Z' {
        if mounted & (1 << (letter as u8 - b'A')) == 0 || is_system_drive(letter) {
            continue;
        }
        let root = format!("{letter}:\\");
        let wide: Vec<_> = root.encode_utf16().chain([0]).collect();
        let kind = drive_type(letter);
        if classify(kind, None).is_none() {
            continue; // Do not open optical drives and network shares.
        }
        let device = storage_device(letter);
        let Some(drive_type) = classify(kind, device.as_ref().map(|(bus, _)| *bus)) else {
            continue;
        };
        let sd = drive_type.is_sd_card();
        let (label, serial, _) = match volume_info(&wide) {
            Ok(info) => info,
            Err(error) => {
                found.extend(device.and_then(|device| unreadable_card(letter, error, device)));
                continue;
            }
        };
        let mut capacity = 0;
        // SAFETY: wide is a terminated drive root. Only capacity is requested.
        if unsafe { GetDiskFreeSpaceExW(wide.as_ptr(), null_mut(), &mut capacity, null_mut()) } == 0
            || capacity < SMALLEST_DRIVE
        {
            continue;
        }
        let path = PathBuf::from(root);
        found.push(DetectedVolume {
            mount_id: Some(serial),
            is_nikon_hint: camera_hint(&label, &path),
            name: if label.is_empty() {
                format!("{letter}:")
            } else {
                format!("{label} ({letter}:)")
            },
            drive_name: if sd {
                "SD"
            } else if drive_type == DriveKind::UsbDrive {
                "USB / removable"
            } else {
                "Internal drive"
            }
            .into(),
            capacity_bytes: capacity,
            capacity_display: format_capacity_human(capacity),
            drive_type,
            protocol: if sd { "SD" } else { "Storage" }.into(),
            path,
        });
    }
    found
}

fn is_system_drive(letter: char) -> bool {
    std::env::var("SystemDrive")
        .unwrap_or_else(|_| "C:".into())
        .eq_ignore_ascii_case(&format!("{letter}:"))
}

pub(super) fn protected(path: &std::path::Path) -> bool {
    use std::path::{Component, Prefix};
    let mut parts = path.components();
    let Some(Component::Prefix(prefix)) = parts.next() else {
        return true;
    };
    let letter = match prefix.kind() {
        Prefix::Disk(c) | Prefix::VerbatimDisk(c) => c as char,
        _ => return true,
    };
    if !is_system_drive(letter) {
        return false;
    }
    let first = parts.find_map(|c| match c {
        Component::Normal(v) => Some(v.to_string_lossy().to_ascii_lowercase()),
        _ => None,
    });
    first.as_deref().is_none_or(|dir| {
        matches!(
            dir,
            "windows" | "program files" | "program files (x86)" | "programdata"
        )
    })
}

/// Where the volume lies on its disk. Needs no administrator rights.
fn partition(letter: char) -> Option<PARTITION_INFORMATION_EX> {
    let device = OpenOptions::new()
        .access_mode(0)
        .open(format!(r"\\.\{letter}:"))
        .ok()?;
    // SAFETY: a zeroed PARTITION_INFORMATION_EX is a valid plain-data value.
    let mut info: PARTITION_INFORMATION_EX = unsafe { std::mem::zeroed() };
    let mut size = 0;
    // SAFETY: the handle is live, and the output buffer has the stated size and
    // outlives this synchronous call.
    let ok = unsafe {
        DeviceIoControl(
            device.as_raw_handle(),
            IOCTL_DISK_GET_PARTITION_INFO_EX,
            std::ptr::null(),
            0,
            std::ptr::from_mut(&mut info).cast(),
            std::mem::size_of_val(&info) as u32,
            &mut size,
            null_mut(),
        )
    };
    (ok != 0).then_some(info)
}

/// Partition style and file system of a drive letter.
pub(super) fn layout(root: &std::path::Path) -> super::boot_card::Layout {
    use super::boot_card::{Layout, PartitionTable};
    use std::os::windows::ffi::OsStrExt;
    use std::path::{Component, Prefix};
    let mut layout = Layout::default();
    let Some(Component::Prefix(prefix)) = root.components().next() else {
        return layout;
    };
    let (Prefix::Disk(letter) | Prefix::VerbatimDisk(letter)) = prefix.kind() else {
        return layout;
    };
    let letter = letter as char;
    let wide: Vec<_> = std::ffi::OsStr::new(&format!("{letter}:\\"))
        .encode_wide()
        .chain([0])
        .collect();
    layout.read_only = volume_info(&wide).is_ok_and(|(_, _, read_only)| read_only);
    let mut name = [0u16; 64];
    // SAFETY: the root is terminated and the output buffer matches its stated length.
    let ok = unsafe {
        GetVolumeInformationW(
            wide.as_ptr(),
            null_mut(),
            0,
            null_mut(),
            null_mut(),
            null_mut(),
            name.as_mut_ptr(),
            name.len() as u32,
        )
    };
    if ok != 0 {
        layout.file_system =
            String::from_utf16_lossy(name.split(|&c| c == 0).next().unwrap_or_default());
    }
    if let Some(info) = partition(letter) {
        layout.table = if info.PartitionStyle == PARTITION_STYLE_GPT {
            PartitionTable::Gpt
        } else if info.PartitionStyle == PARTITION_STYLE_MBR && info.StartingOffset == 0 {
            // Windows reports a card without a partition table as MBR at offset 0.
            PartitionTable::None
        } else if info.PartitionStyle == PARTITION_STYLE_MBR {
            layout.first_partition = Some(info.PartitionNumber == 1);
            PartitionTable::Mbr
        } else {
            PartitionTable::Unknown
        };
    }
    layout
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[ignore = "read-only: set ZF_TEST_UNFORMATTED to the letter of a drive without a file system"]
    fn unformatted_card_is_listed_as_unreadable() {
        let letter = std::env::var("ZF_TEST_UNFORMATTED").unwrap().chars().next().unwrap();
        let card = volumes().into_iter().find(|v| v.path.to_string_lossy().contains(letter)).unwrap();
        assert!(!card.readable() && card.still_mounted() && card.capacity_bytes >= SMALLEST_DRIVE);
        let check = super::super::inspect_boot_card(&card.path);
        assert_eq!(check.problems, [super::super::CardProblem::Unreadable]);
    }

    // Small PCs have built-in storage that reports the bus of an SD card.
    #[test]
    fn built_in_storage_is_never_a_card() {
        use windows_sys::Win32::Storage::FileSystem::{BusTypeNvme, BusTypeSata};
        for bus in [BusTypeSd, BusTypeMmc] {
            assert_eq!(classify(DRIVE_FIXED, Some(bus)), Some(DriveKind::Other));
            assert_eq!(classify(DRIVE_REMOVABLE, Some(bus)), Some(DriveKind::SdCard));
        }
        for bus in [Some(BusTypeSata), Some(BusTypeNvme), None] {
            assert_eq!(classify(DRIVE_FIXED, bus), Some(DriveKind::Other));
            assert_eq!(classify(DRIVE_REMOVABLE, bus), Some(DriveKind::UsbDrive));
        }
        assert_eq!(classify(DRIVE_FIXED, Some(BusTypeUsb)), Some(DriveKind::UsbDrive));
        for no_disk in [0, 1, 4, 5] {
            assert_eq!(classify(no_disk, Some(BusTypeUsb)), None);
        }
        // The drive with Windows and a missing drive are never offered for formatting.
        let system = std::env::var("SystemDrive").unwrap().chars().next().unwrap();
        assert!(!may_format(system) && !may_format('A'));
    }
}
