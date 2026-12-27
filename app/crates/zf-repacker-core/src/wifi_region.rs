//! The Wi-Fi region patch: two instructions that send the chosen Nikon Wi-Fi region, with the country
//! letters "AA", instead of the camera's own number and letters. It is not a mod bank, so no preset and no full release ever turns it on.

use std::sync::OnceLock;

use serde::Deserialize;

use crate::constants::STOCK_EG_SHA256;
use crate::error::RepackError;
use crate::modlib::{va_to_eg_offset, XorRecord};

pub const WIFI_REGION_ID: &str = "44-wifi-region";
/// Copied from `scripts/library/options/44-wifi-region.json` by `sync-zf-mods.py`.
const DATA: &str = include_str!("../../../embedded/wifi-region.json");

/// The place of the three instructions `mov w10, #0x4141`, one that stays Nikon's, `mov w8, #N`.
const AT: u64 = 0x4076_2B18;
pub(crate) const SIZE: usize = 12;

fn instructions(number: u32) -> [u8; SIZE] {
    let words = [0x5288_282A, 0xF2A0_8FA9, 0x5280_0008 | number << 5];
    std::array::from_fn(|i| words[i / 4].to_le_bytes()[i % 4])
}

#[derive(Deserialize)]
struct Option44 {
    schema: String,
    id: String,
    stock_eg_sha256: String,
    va: String,
    size: usize,
    stock_sha16: String,
    default: String,
    /// `[name in the app, number sent, XOR mask]`, in the order of the dropdown.
    choices: Vec<(String, u32, String)>,
}

fn data() -> &'static Option44 {
    static CELL: OnceLock<Option44> = OnceLock::new();
    CELL.get_or_init(|| {
        let data: Option44 = serde_json::from_str(DATA).expect("built-in Wi-Fi region data");
        assert!(data.schema == "zf-mod-option/v1" && data.id == WIFI_REGION_ID);
        assert!(data.size == SIZE && data.va == format!("{AT:#x}"));
        assert_eq!(data.stock_eg_sha256, STOCK_EG_SHA256);
        data
    })
}

/// The names in the order of the dropdown.
pub fn wifi_regions() -> impl Iterator<Item = &'static str> {
    data().choices.iter().map(|c| c.0.as_str())
}

pub fn default_wifi_region() -> &'static str {
    &data().default
}

fn choice(region: &str) -> Result<&'static (String, u32, String), RepackError> {
    data().choices.iter().find(|c| c.0 == region).ok_or_else(|| {
        let valid: Vec<_> = wifi_regions().collect();
        RepackError::ModSelection(format!(
            "unknown Wi-Fi region '{region}' (valid: {})",
            valid.join(", ")
        ))
    })
}

pub fn validate_wifi_region(region: &str) -> Result<(), RepackError> {
    choice(region).map(|_| ())
}

pub(crate) fn record(region: &str) -> Result<XorRecord, RepackError> {
    let (data, choice) = (data(), choice(region)?);
    Ok((data.va.clone(), data.size, data.stock_sha16.clone(), choice.2.clone()))
}

/// The finished EG must send the letters and the number of this region.
pub(crate) fn check_written(eg: &[u8], region: &str) -> Result<(), RepackError> {
    let at = va_to_eg_offset(AT)?;
    if eg[at..at + SIZE] != instructions(choice(region)?.1) {
        return Err(RepackError::VerificationFailed(format!(
            "Wi-Fi region {region} was not written correctly"
        )));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_list_is_exactly_the_documented_one() {
        let names: Vec<_> = wifi_regions().collect();
        assert_eq!(names, ["4-6", "1-3", "20-22", "17-19", "25", "23-24", "8-10", "14-16", "7"]);
        assert_eq!(default_wifi_region(), "4-6");
        for (name, number, mask) in &data().choices {
            // The highest number of the group is sent.
            assert_eq!(name.rsplit('-').next().unwrap(), number.to_string());
            let nikon = [0x7940_13EA_u32, 0xF2A0_8FA9, 0xB940_0FE8].map(u32::to_le_bytes).concat();
            let mask = hex::decode(mask).unwrap();
            let sent: Vec<_> = nikon.iter().zip(&mask).map(|(a, b)| a ^ b).collect();
            assert_eq!((sent.as_slice(), mask.len()), (&instructions(*number)[..], SIZE), "{name}");
        }
        for bad in ["", "6", "11-13", "26-28", "4-6 "] {
            assert!(validate_wifi_region(bad).is_err(), "{bad:?}");
        }
    }

    #[test]
    fn a_region_is_never_the_official_release() {
        use crate::modlib::{all_bank_ids, resolve_bank_selection};
        let banks = all_bank_ids().unwrap();
        let without = resolve_bank_selection(&banks).unwrap();
        assert!(without.all_banks_selected && without.wifi_region.is_none());
        let with = without.clone().with_wifi_region(Some("4-6")).unwrap();
        assert!(!with.all_banks_selected && !with.official_hash_applicable);
        assert_eq!(with.total_changed_bytes, without.total_changed_bytes + SIZE);
        assert_eq!(with.resolved_features.last().unwrap(), WIFI_REGION_ID);
        assert!(without.with_wifi_region(Some("11-13")).is_err());
    }

    #[test]
    #[ignore = "set ZF_STOCK_EG to Nikon's C 3.01 EG"]
    fn every_region_builds_and_the_original_comes_back() {
        use crate::modlib::{build_eg_from_stock_eg, AfModelSelection, KeylessEgRequest};
        let stock_path = std::path::PathBuf::from(std::env::var_os("ZF_STOCK_EG").unwrap());
        let stock = std::fs::read(&stock_path).unwrap();
        let dir = std::env::temp_dir().join(format!("zf-wifi-region-{}", std::process::id()));
        std::fs::create_dir(&dir).unwrap();
        let at = va_to_eg_offset(AT).unwrap();
        let build = |region: Option<&str>| {
            let out = dir.join(format!("{}.eg.bin", region.unwrap_or("none")));
            let receipt = build_eg_from_stock_eg(&KeylessEgRequest {
                stock_eg_path: stock_path.clone(),
                keep_unknown_models: false,
                selected_banks: Vec::new(),
                af_selection: AfModelSelection::all_stock(),
                wifi_region: region.map(Into::into),
                target_version: "03.01.00".into(),
                output_eg_path: out.clone(),
            })
            .unwrap();
            assert_eq!(receipt.wifi_region.as_deref(), region);
            let built = std::fs::read(&out).unwrap();
            std::fs::remove_file(out).unwrap();
            built
        };
        let plain = build(None);
        assert_eq!(plain[at..at + SIZE], stock[at..at + SIZE]);
        for region in wifi_regions() {
            let built = build(Some(region));
            check_written(&built, region).unwrap();
            // Only the instructions and the CRC at the end differ from a build without it.
            let changed: Vec<_> = (0..built.len()).filter(|&i| built[i] != plain[i]).collect();
            assert!(changed.iter().all(|i| (at..at + SIZE).contains(i) || *i >= built.len() - 2));
            assert!(crate::stock_repair::clean_eg(built).unwrap().eg == stock, "{region}");
        }
        std::fs::remove_dir(dir).unwrap();
    }
}
