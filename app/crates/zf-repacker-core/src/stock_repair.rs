//! Rebuild Nikon's original C 3.01 EG from the EG of a modded camera, whoever made the mods.
//!
//! Four things bring it back, and none of them is Nikon's firmware:
//! 1. The list of the areas that Nikon left empty. Mods put their code there.
//! 2. A repair code: sums over the original that find and correct a limited number of changed
//!    places, such as hooks. It needs a firmware that is still almost entirely Nikon's.
//! 3. For the AF models of zf-mods, the mod library's differences to Nikon's.
//! 4. For AF models from someone else, one published model of each kind. The mod library's difference
//!    turns it into Nikon's, so it is locked with a key made from Nikon's own firmware. Only a file
//!    from a real camera opens it; the app alone never holds any Nikon data.
//!
//! The result counts only if it has Nikon's SHA-256.

use std::io::{Read, Write};
use std::ops::Range;

use flate2::read::ZlibDecoder;
use flate2::write::ZlibEncoder;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

use crate::constants::{EG_PAYLOAD_SIZE, EG_SIZE_WITH_CRC, STOCK_EG_PAYLOAD_SHA256};
use crate::crypto::{crc16_xmodem, sha256_hex};
use crate::error::RepackError;
use crate::modlib::{
    container, load_and_verify_af_variant, va_to_eg_offset, AfSlotHeaderJson, LoadedContainer,
    NOR_EG_BASE, NOR_FULL_SIZE,
};

/// Built by `cargo run --release -p zf-repacker-core --example build-stock-repair`.
const STOCK_REPAIR: &[u8] = include_bytes!("../../../embedded/stock-repair.zlib");
const SCHEMA: &str = "zf-stock-repair/v5";
/// Shorter empty areas are left to the repair code.
const MIN_EMPTY: usize = 32;
/// 4-byte places outside the AF models that may differ. A complete zf-mods build changes about 3,200.
const MAIN_WORDS: usize = 65_536;

/// Sums over 4-byte words, a sparse set reconciliation ("invertible Bloom lookup table").
///
/// Every word `w` at place `p` is added to three cells as `(w, w * (p + 1))` modulo a prime. After
/// subtracting the sums of a changed file, a cell with one changed place holds `(d, d * (p + 1))`,
/// which gives both the place and the difference. Correcting it frees further cells.
struct RepairCode {
    cells: Vec<[u64; 2]>,
}

const PRIME: u64 = (1 << 61) - 1;

fn add(a: u64, b: u64) -> u64 {
    let sum = a + b;
    if sum >= PRIME {
        sum - PRIME
    } else {
        sum
    }
}

fn sub(a: u64, b: u64) -> u64 {
    add(a, PRIME - b)
}

fn mul(a: u64, b: u64) -> u64 {
    let wide = u128::from(a) * u128::from(b);
    add(wide as u64 & PRIME, (wide >> 61) as u64)
}

fn inverse(a: u64) -> u64 {
    let (mut result, mut base, mut power) = (1, a, PRIME - 2);
    while power > 0 {
        if power & 1 == 1 {
            result = mul(result, base);
        }
        base = mul(base, base);
        power >>= 1;
    }
    result
}

/// The three cells of a place, one in each third of the table.
fn cells_of(place: u64, third: usize) -> [usize; 3] {
    let mut state = place;
    std::array::from_fn(|i| {
        state = state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = state;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^= z >> 31;
        state = z;
        i * third + (z % third as u64) as usize
    })
}

fn word(chunk: &[u8]) -> u64 {
    let mut bytes = [0; 4];
    bytes[..chunk.len()].copy_from_slice(chunk);
    u64::from(u32::from_le_bytes(bytes))
}

impl RepairCode {
    fn cell_count(words: usize) -> usize {
        words * 27 / 20 / 3 * 3
    }

    fn of(data: &[u8], cell_count: usize) -> Self {
        let mut cells = vec![[0; 2]; cell_count];
        for (place, chunk) in (0u64..).zip(data.chunks(4)) {
            let value = word(chunk);
            if value != 0 {
                for i in cells_of(place, cell_count / 3) {
                    cells[i] = [add(cells[i][0], value), add(cells[i][1], value * (place + 1))];
                }
            }
        }
        Self { cells }
    }

    /// Correct `data`. False if too much was changed; `data` is then unusable.
    fn repair(&self, data: &mut [u8]) -> bool {
        let third = self.cells.len() / 3;
        let places = data.len().div_ceil(4) as u64;
        let mut diff = Self::of(data, self.cells.len()).cells;
        for (cell, stock) in diff.iter_mut().zip(&self.cells) {
            *cell = [sub(stock[0], cell[0]), sub(stock[1], cell[1])];
        }
        let mut queue: Vec<usize> = (0..diff.len()).collect();
        let mut corrected = 0;
        while let Some(i) = queue.pop() {
            let [change, weighted] = diff[i];
            if change == 0 {
                continue;
            }
            let number = mul(weighted, inverse(change));
            if number == 0 || number > places || !cells_of(number - 1, third).contains(&i) {
                continue; // more than one changed place in this cell
            }
            let at = (number - 1) as usize * 4;
            let end = data.len().min(at + 4);
            let fixed = add(word(&data[at..end]), change);
            corrected += 1;
            if fixed > u64::from(u32::MAX) || corrected > self.cells.len() {
                return false;
            }
            data[at..end].copy_from_slice(&(fixed as u32).to_le_bytes()[..end - at]);
            for j in cells_of(number - 1, third) {
                diff[j] = [sub(diff[j][0], change), sub(diff[j][1], weighted)];
                queue.push(j);
            }
        }
        diff.iter().all(|cell| *cell == [0, 0])
    }

    fn take(blob: &mut &[u8], cell_count: usize) -> Option<Self> {
        let raw = take(blob, cell_count * 16)?;
        let numbers = raw.as_chunks::<8>().0.iter().map(|b| u64::from_le_bytes(*b));
        let numbers: Vec<_> = numbers.collect();
        let cells = numbers.as_chunks::<2>().0.to_vec();
        cells.iter().flatten().all(|v| *v < PRIME).then_some(Self { cells })
    }

    fn bytes(&self) -> impl Iterator<Item = u8> + '_ {
        self.cells.iter().flatten().flat_map(|v| v.to_le_bytes())
    }
}

fn take<'a>(blob: &mut &'a [u8], len: usize) -> Option<&'a [u8]> {
    let (head, tail) = blob.split_at_checked(len)?;
    *blob = tail;
    Some(head)
}

/// Start of the file; the cells follow in this order.
#[derive(Serialize, Deserialize)]
struct Header {
    schema: String,
    /// `[bytes since the end of the previous area, length, value]`
    empty: Vec<(usize, usize, u8)>,
    main_cells: usize,
    /// SHA-256 of Nikon's firmware with zeros in place of the AF models.
    main_sha256: String,
    slots: Vec<SlotHeader>,
}

#[derive(Serialize, Deserialize)]
struct SlotHeader {
    id: String,
    len: usize,
    /// The included published model, as named in the mod library, and its size here.
    variant: String,
    locked: usize,
    /// SHA-256 of Nikon's model data.
    sha256: String,
}

struct Slot {
    header: SlotHeader,
    locked: Vec<u8>,
}

struct Repair {
    empty: Vec<(Range<usize>, u8)>,
    main: RepairCode,
    main_sha256: String,
    slots: Vec<Slot>,
}

impl Repair {
    fn load() -> Result<Self, RepackError> {
        let bad = || RepackError::ModLibrary("the built-in repair data is damaged".into());
        let mut raw = Vec::new();
        ZlibDecoder::new(STOCK_REPAIR).read_to_end(&mut raw).map_err(|_| bad())?;
        Self::parse(&raw).ok_or_else(bad)
    }

    fn parse(raw: &[u8]) -> Option<Self> {
        let mut blob = raw;
        let len = u32::from_le_bytes(take(&mut blob, 4)?.try_into().ok()?) as usize;
        let header: Header = serde_json::from_slice(take(&mut blob, len)?).ok()?;
        if header.schema != SCHEMA {
            return None;
        }
        let (mut empty, mut end) = (Vec::with_capacity(header.empty.len()), 0);
        for (gap, len, value) in header.empty {
            let start = end + gap;
            end = start + len;
            empty.push((start..end, value));
        }
        if end > EG_PAYLOAD_SIZE {
            return None;
        }
        let main = RepairCode::take(&mut blob, header.main_cells)?;
        let mut slots = Vec::new();
        for header in header.slots {
            let locked = take(&mut blob, header.locked)?.to_vec();
            slots.push(Slot { header, locked });
        }
        blob.is_empty().then_some(Self { empty, main, main_sha256: header.main_sha256, slots })
    }
}

/// Where one AF model lies in the EG. All its variants use the same places.
struct ModelPlaces {
    ranges: Vec<Range<usize>>,
    len: usize,
    /// Start of the model file in the EG.
    base: usize,
    /// The complete model file, including parts that are the same in every variant.
    file: Range<usize>,
}

impl ModelPlaces {
    fn new(lib: &LoadedContainer, slot: &AfSlotHeaderJson) -> Result<Self, RepackError> {
        let variant = slot
            .variants
            .iter()
            .find(|v| !v.is_stock)
            .ok_or_else(|| RepackError::ModLibrary(format!("AF slot {} is empty", slot.id)))?;
        let (records, _) = load_and_verify_af_variant(lib, &slot.id, &variant.id)?;
        let mut ranges = Vec::new();
        for record in &records {
            let start = va_to_eg_offset(record.va)?;
            ranges.push(start..start + record.xor_bytes.len());
        }
        // The Auto mode models have such parts. The files of the others start and end with their range.
        let file_len = match slot.id.as_str() {
            "auto_animal" => 1_083_248,
            "auto_vehicle" => 1_042_864,
            _ => 0,
        };
        let base = va_to_eg_offset(slot.nor_va)?;
        let start = ranges.iter().map(|r| r.start).fold(base, usize::min);
        let end = ranges.iter().map(|r| r.end).fold(base + file_len, usize::max);
        Ok(Self {
            base,
            file: start..end,
            len: ranges.iter().map(|r| r.len()).sum(),
            ranges,
        })
    }

    fn read(&self, eg: &[u8]) -> Option<Vec<u8>> {
        let mut out = Vec::with_capacity(self.len);
        for range in &self.ranges {
            out.extend_from_slice(eg.get(range.clone())?);
        }
        Some(out)
    }

    fn write(&self, eg: &mut [u8], mut model: &[u8]) {
        for range in &self.ranges {
            let (head, tail) = model.split_at(range.len());
            eg[range.clone()].copy_from_slice(head);
            model = tail;
        }
    }

    /// The model data of a published model file (`PCNNP….BIN` or `QDATA_….BIN`).
    fn read_file(&self, file: &[u8]) -> Option<Vec<u8>> {
        let data = if file.starts_with(b"Z8M1") {
            file.get(64..).filter(|d| d.len() == self.len)?
        } else {
            file.get(4..13).filter(|name| name == b"XM6NeuPro")?;
            file
        };
        let mut out = Vec::with_capacity(self.len);
        for range in &self.ranges {
            out.extend_from_slice(data.get(range.start - self.base..range.end - self.base)?);
        }
        Some(out)
    }
}

/// Lock or unlock data with a key that only Nikon's firmware gives. `main` is that firmware with
/// zeros in place of the AF models.
fn lock(main: &[u8], slot: &str, data: &mut [u8]) {
    use ctr::cipher::{KeyIvInit, StreamCipher};
    let secret = sha256_hex(&[b"zf-mods AF models ".as_slice(), main].concat());
    let key: [u8; 32] = Sha256::digest(format!("{slot} {secret}")).into();
    // Every slot has its own key and is locked only once, so the counter can start at zero.
    ctr::Ctr128BE::<aes::Aes256>::new(&key.into(), &[0; 16].into()).apply_keystream(data);
}

fn xor(a: &[u8], b: &[u8]) -> Vec<u8> {
    a.iter().zip(b).map(|(a, b)| a ^ b).collect()
}

/// The difference between a model of the mod library and Nikon's.
fn difference(lib: &LoadedContainer, slot: &str, variant: &str) -> Result<Vec<u8>, RepackError> {
    let (records, _) = load_and_verify_af_variant(lib, slot, variant)?;
    Ok(records.into_iter().flat_map(|r| r.xor_bytes).collect())
}

/// Nikon's model, worked out from the included published one.
fn unlock_stock_model(
    lib: &LoadedContainer,
    slot: &AfSlotHeaderJson,
    repair: &Slot,
    main: &[u8],
) -> Result<Vec<u8>, RepackError> {
    let mut packed = repair.locked.clone();
    lock(main, &slot.id, &mut packed);
    let mut published = Vec::new();
    let unpacked = ZlibDecoder::new(packed.as_slice()).read_to_end(&mut published);
    let stock = xor(&published, &difference(lib, &slot.id, &repair.header.variant)?);
    if unpacked.is_err() || sha256_hex(&stock) != repair.header.sha256 {
        return Err(RepackError::ModLibrary("the built-in repair data is outdated".into()));
    }
    Ok(stock)
}

/// Nikon's model, worked out from one that zf-mods offers. No release had any other models.
fn stock_model(
    lib: &LoadedContainer,
    slot: &AfSlotHeaderJson,
    repair: &Slot,
    found: Vec<u8>,
) -> Result<Option<Vec<u8>>, RepackError> {
    let is_stock = |data: &[u8]| sha256_hex(data) == repair.header.sha256;
    if found.len() != repair.header.len {
        return Ok(None);
    }
    if is_stock(&found) {
        return Ok(Some(found));
    }
    for variant in slot.variants.iter().filter(|v| !v.is_stock) {
        let candidate = xor(&found, &difference(lib, &slot.id, &variant.id)?);
        if is_stock(&candidate) {
            return Ok(Some(candidate));
        }
    }
    Ok(None)
}

/// The EG inside a 128 MiB NOR backup, or the file itself.
fn eg_of(file: &[u8]) -> &[u8] {
    if file.len() == NOR_FULL_SIZE {
        &file[NOR_EG_BASE..NOR_EG_BASE + EG_SIZE_WITH_CRC]
    } else {
        file
    }
}

/// An AF model that is neither Nikon's nor from zf-mods.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnknownModel {
    /// Slot in the mod library, such as `bird`.
    pub slot: String,
    pub name: String,
    /// The complete model file in the EG.
    pub place: Range<usize>,
    /// Nikon's model is back in its place. If not, the unknown one is still there.
    pub restored: bool,
    /// What the file held at `place`.
    pub found: Vec<u8>,
}

#[derive(Debug)]
pub struct CleanEg {
    /// Nikon's original C 3.01 EG, sealed with its CRC. Only an unknown AF model that could not be
    /// replaced differs from it.
    pub eg: Vec<u8>,
    /// AF models in the given file that were not from zf-mods.
    pub unknown: Vec<UnknownModel>,
}

/// Rebuild Nikon's C 3.01 EG from an EG with mods, and name the AF models from someone else.
/// It works in the given buffer, without a second copy of the firmware.
pub fn clean_eg(eg: Vec<u8>) -> Result<CleanEg, RepackError> {
    clean_with(eg, Repair::load)
}

fn clean_with(
    mut eg: Vec<u8>,
    load: impl FnOnce() -> Result<Repair, RepackError>,
) -> Result<CleanEg, RepackError> {
    let refuse = || {
        RepackError::StockEgMismatch(
            "Nikon's original C 3.01 could not be rebuilt from this file. It is damaged, belongs \
             to another firmware version, or holds mods that changed too much. Install Nikon's C 3.01 \
             from an SD card first, or choose a file with the original C 3.01 EG."
                .into(),
        )
    };
    if eg.len() != EG_SIZE_WITH_CRC && eg.len() != EG_PAYLOAD_SIZE {
        return Err(refuse());
    }
    eg.truncate(EG_PAYLOAD_SIZE);
    let mut out = eg;
    let mut unknown = Vec::new();
    let is_stock = |data: &[u8]| sha256_hex(data) == STOCK_EG_PAYLOAD_SHA256;
    if !is_stock(&out) {
        let lib = container()?;
        let repair = load()?;
        let slots: Vec<_> = lib.header.af_slots.iter().zip(&repair.slots).collect();
        if repair.slots.len() != lib.header.af_slots.len()
            || slots.iter().any(|(slot, repair)| slot.id != repair.header.id)
        {
            return Err(RepackError::ModLibrary("the built-in repair data is outdated".into()));
        }
        // Unpacking the models takes most of the time, so every subject gets its own thread.
        let models = std::thread::scope(|scope| {
            let jobs: Vec<_> = slots
                .iter()
                .map(|&(slot, repair)| {
                    let eg = &out[..];
                    scope.spawn(move || -> Result<_, RepackError> {
                        let places = ModelPlaces::new(lib, slot)?;
                        let found = places.read(eg).ok_or_else(refuse)?;
                        let stock = stock_model(lib, slot, repair, found)?;
                        let foreign = if stock.is_none() {
                            places.read(eg).map(|model| (model, eg[places.file.clone()].to_vec()))
                        } else {
                            None
                        };
                        Ok((places, stock, foreign))
                    })
                })
                .collect();
            jobs.into_iter()
                .map(|job| job.join().unwrap_or_else(|_| Err(refuse())))
                .collect::<Result<Vec<_>, _>>()
        })?;

        for (range, value) in &repair.empty {
            out[range.clone()].fill(*value);
        }
        for (places, ..) in &models {
            places.write(&mut out, &vec![0; places.len]);
        }
        if !repair.main.repair(&mut out) || sha256_hex(&out) != repair.main_sha256 {
            return Err(refuse());
        }
        // Unlock Nikon's models first: the key is the firmware without any AF model.
        let stocks: Vec<_> = models
            .iter()
            .zip(&slots)
            .map(|((_, stock, _), (slot, repair))| match stock {
                Some(_) => None,
                None => unlock_stock_model(lib, slot, repair, &out).ok(),
            })
            .collect();
        for (((places, stock, foreign), unlocked), (slot, _)) in models.into_iter().zip(stocks).zip(&slots) {
            let restored = unlocked.is_some();
            if let Some(stock) = stock.or(unlocked) {
                places.write(&mut out, &stock);
            }
            if let Some((model, found)) = foreign {
                if !restored {
                    places.write(&mut out, &model);
                }
                unknown.push(UnknownModel {
                    restored,
                    slot: slot.id.clone(),
                    name: slot.name.clone(),
                    place: places.file,
                    found,
                });
            }
        }
        // The rest and every other AF model were proven one by one above.
        if unknown.iter().all(|model| model.restored) && !is_stock(&out) {
            return Err(refuse());
        }
    }
    out.extend_from_slice(&crc16_xmodem(&out).to_be_bytes());
    Ok(CleanEg { eg: out, unknown })
}

fn pack(data: &[u8]) -> Result<Vec<u8>, RepackError> {
    let mut out = ZlibEncoder::new(Vec::new(), flate2::Compression::best());
    let packed = out.write_all(data).and_then(|()| out.finish());
    packed.map_err(|e| RepackError::ModLibrary(e.to_string()))
}

/// Build the content of `embedded/stock-repair.zlib` from Nikon's own EG.
/// `models` are published model files, one that the mod library offers for each AF model.
pub fn build_repair_data(stock_eg: &[u8], models: &[Vec<u8>]) -> Result<Vec<u8>, RepackError> {
    let fail = |text: String| RepackError::ModLibrary(text);
    let mut stock = eg_of(stock_eg).get(..EG_PAYLOAD_SIZE).unwrap_or_default().to_vec();
    if sha256_hex(&stock) != STOCK_EG_PAYLOAD_SHA256 {
        return Err(fail("this is not Nikon's C 3.01 EG".into()));
    }
    let lib = container()?;
    let (mut slots, mut published) = (Vec::new(), Vec::new());
    let mut in_model = vec![false; stock.len()];
    for slot in &lib.header.af_slots {
        let places = ModelPlaces::new(lib, slot)?;
        let model = places.read(&stock).unwrap_or_default();
        let mut found = None;
        for file in models.iter().filter_map(|file| places.read_file(file)) {
            for variant in slot.variants.iter().filter(|v| !v.is_stock) {
                if xor(&file, &difference(lib, &slot.id, &variant.id)?) == model {
                    found = Some((variant.id.clone(), file.clone()));
                }
            }
        }
        published.push(found.ok_or_else(|| {
            fail(format!("no file with a library model for {}", slot.name))
        })?);
        for range in &places.ranges {
            in_model[range.clone()].fill(true);
        }
        slots.push((slot.id.clone(), places.len, sha256_hex(&model)));
    }

    let (mut empty, mut end, mut at) = (Vec::new(), 0, 0);
    while at < stock.len() {
        let value = stock[at];
        let len = (at..stock.len()).take_while(|&i| stock[i] == value && !in_model[i]).count();
        if len >= MIN_EMPTY && (value == 0 || value == 0xFF) {
            empty.push((at - end, len, value));
            end = at + len;
        }
        at += len.max(1);
    }
    for (byte, _) in stock.iter_mut().zip(&in_model).filter(|(_, &model)| model) {
        *byte = 0;
    }
    let (mut headers, mut data) = (Vec::new(), Vec::new());
    for ((id, len, sha256), (variant, model)) in slots.into_iter().zip(published) {
        let mut packed = pack(&model)?;
        lock(&stock, &id, &mut packed);
        data.extend_from_slice(&packed);
        headers.push(SlotHeader { id, sha256, len, variant, locked: packed.len() });
    }
    let main = RepairCode::of(&stock, RepairCode::cell_count(MAIN_WORDS));
    let header = Header {
        schema: SCHEMA.into(),
        empty,
        main_cells: main.cells.len(),
        main_sha256: sha256_hex(&stock),
        slots: headers,
    };
    let header = serde_json::to_vec(&header).map_err(|e| fail(e.to_string()))?;
    let mut raw = (header.len() as u32).to_le_bytes().to_vec();
    raw.extend(header);
    raw.extend(main.bytes());
    raw.extend(data);
    pack(&raw)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_code_corrects_unknown_places_and_refuses_too_many() {
        let stock: Vec<u8> = (0..400_001u32).map(|i| (i.wrapping_mul(2_654_435_761) >> 13) as u8).collect();
        let code = RepairCode::of(&stock, RepairCode::cell_count(4_096));
        for (changes, works) in [(0, true), (1, true), (4_096, true), (8_000, false)] {
            let mut data = stock.clone();
            for i in 0..changes {
                data[(i * 48 + 5) % stock.len()] ^= 0x5A;
            }
            *data.last_mut().unwrap() ^= u8::from(changes > 0);
            assert_eq!(code.repair(&mut data), works, "{changes}");
            assert_eq!(data == stock, works, "{changes}");
        }
    }

    /// A new mod library with other AF models needs new repair data.
    #[test]
    fn the_repair_data_fits_the_library() {
        let lib = container().unwrap();
        let repair = Repair::load().unwrap();
        assert_eq!(repair.slots.len(), lib.header.af_slots.len());
        for (slot, repair) in lib.header.af_slots.iter().zip(&repair.slots) {
            assert_eq!(slot.id, repair.header.id);
            assert_eq!(ModelPlaces::new(lib, slot).unwrap().len, repair.header.len);
        }
    }

    #[test]
    #[ignore = "set ZF_STOCK_EG to Nikon's C 3.01 EG"]
    fn an_unknown_model_that_cannot_be_replaced_stays_and_is_named() {
        let stock = std::fs::read(std::env::var_os("ZF_STOCK_EG").unwrap()).unwrap();
        let lib = container().unwrap();
        let places = ModelPlaces::new(lib, &lib.header.af_slots[0]).unwrap();
        let mut modded = stock.clone();
        places.write(&mut modded, &vec![0x5A; places.len]);
        let clean = clean_eg(modded.clone()).unwrap();
        assert!(clean.unknown.len() == 1 && clean.unknown[0].restored);
        assert!(clean.eg == stock);

        let damaged = || {
            let mut repair = Repair::load()?;
            repair.slots[0].locked[100] ^= 1;
            Ok(repair)
        };
        let clean = clean_with(modded.clone(), damaged).unwrap();
        assert!(clean.unknown.len() == 1 && !clean.unknown[0].restored);
        assert!(clean.eg[..EG_PAYLOAD_SIZE] == modded[..EG_PAYLOAD_SIZE]);
    }
}
