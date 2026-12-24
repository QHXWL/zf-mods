//! Public Nikon Zf C 3.01 firmware package layout constants.
//!
//! Zero private keys, AES keys, IVs/counters, K8 digest suffixes, XOR streams,
//! or proprietary firmware payloads are stored anywhere in this crate.

pub const PACKAGE_MAGIC: [u8; 4] = [0x42, 0x06, 0x01, 0xF5];
pub const PACKAGE_SIZE: usize = 107_820_261;
pub const BODY_OFFSET: usize = 0x260;
pub const BODY_SIZE: usize = 107_819_653;

pub const HEADER_REV_START: usize = 0x220;
pub const HEADER_REV_END: usize = 0x240;
pub const HEADER_DIGEST_START: usize = 0x240;
pub const HEADER_DIGEST_END: usize = 0x254;
pub const HEADER_TAIL_START: usize = 0x254;
pub const HEADER_TAIL_END: usize = 0x260;

pub const STOCK_PACKAGE_SHA256: &str =
    "bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6";
pub const STOCK_BODY_SHA256: &str =
    "e9e009c1fd41a3ecc70e78b044c68860072a5c14543e80e57ef1615d386a1200";
pub const STOCK_EG_SHA256: &str =
    "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8";
pub const STOCK_EG_PAYLOAD_SHA256: &str =
    "6891edd22d9a40042e4718480d29082682bbd12aea172c51f4f164b97f74fe08";

pub const EG_BODY_OFFSET: usize = 0x8E0D4;
pub const EG_SIZE_WITH_CRC: usize = 79_144_343;
pub const EG_PAYLOAD_SIZE: usize = 79_144_341;

pub const EG_LABEL_OFFSET: usize = 0x70;
pub const EG_LABEL_LEN: usize = 16;
pub const STOCK_EG_LABEL: &str = "eg2110_030100.bi";

pub const K8_SIZE: usize = 8;
pub const AES_KEY_SIZE: usize = 32;
pub const CTR_IV_SIZE: usize = 16;

pub const AUTH_STATUS: &str = "PACKAGED_INTERNAL_INTEGRITY_ONLY";
pub const RECEIPT_SCHEMA: &str = "zf-fw-repacker.zf-c301/v1";
pub const TARGET_ID: &str = "zf-c301";
pub const MODEL_NAME: &str = "Nikon Zf";
pub const BASE_VERSION: &str = "C 3.01";

#[derive(Debug, Clone, Copy)]
pub struct VersionSiteSpec {
    pub offset: usize,
    pub va_or_lma: &'static str,
    pub role: &'static str,
}

/// The three coherent `Ver.XX.YY.ZZ` (12-byte) version records inside `eg2110`.
pub const VERSION_SITES: [VersionSiteSpec; 3] = [
    VersionSiteSpec {
        offset: 0x014EAA8C,
        va_or_lma: "VA 0x4164AA8C",
        role: "Installed-version identity",
    },
    VersionSiteSpec {
        offset: 0x04A9A5B2,
        va_or_lma: "LMA 0x44BFA5B2",
        role: "Build-string consistency",
    },
    VersionSiteSpec {
        offset: 0x04B7A588,
        va_or_lma: "LMA 0x44CDA588",
        role: "Candidate admission version",
    },
];

pub const VERSION_RECORD_LEN: usize = 12; // "Ver.XX.YY.ZZ"
pub const VERSION_PREFIX: &[u8; 4] = b"Ver.";
