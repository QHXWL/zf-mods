//! Turning a modded C 3.01 EG back into Nikon's original.
use zf_repacker_core::constants::{EG_SIZE_WITH_CRC, STOCK_EG_SHA256};
use zf_repacker_core::crypto::sha256_hex;
use zf_repacker_core::stock_repair::clean_eg;

#[test]
fn an_unknown_file_is_refused() {
    assert!(clean_eg(vec![0; 16]).is_err());
    let err = clean_eg(vec![0x5A; EG_SIZE_WITH_CRC]).unwrap_err();
    assert!(err.to_string().contains("could not be rebuilt"), "{err}");
}

/// ZF_TEST_MODDED: files separated by ':' (EG or 128 MiB backup).
#[test]
#[ignore = "set ZF_TEST_MODDED to real modded files"]
fn real_modded_files_give_the_exact_original() {
    let list = std::env::var("ZF_TEST_MODDED").expect("set ZF_TEST_MODDED");
    for path in list.split(':') {
        let raw = std::fs::read(path).unwrap();
        let eg = if raw.len() == 0x0800_0000 {
            raw[0x16_0000..0x16_0000 + EG_SIZE_WITH_CRC].to_vec()
        } else {
            raw
        };
        let start = std::time::Instant::now();
        let stock = clean_eg(eg).unwrap_or_else(|e| panic!("{path}: {e}"));
        let unknown: Vec<_> = stock.unknown.iter().map(|m| &m.slot).collect();
        println!("{:.2} s {path} unknown {unknown:?}", start.elapsed().as_secs_f32());
        assert_eq!(sha256_hex(&stock.eg), STOCK_EG_SHA256, "{path}");
    }
}
