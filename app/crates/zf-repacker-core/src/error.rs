use std::path::PathBuf;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum RepackError {
    #[error("I/O error at {path}: {source}")]
    Io {
        path: PathBuf,
        #[source]
        source: std::io::Error,
    },

    #[error("input is not a regular file: {0}")]
    NotAFile(PathBuf),

    #[error("invalid {label} size: expected {expected} bytes, got {actual} bytes")]
    InvalidSize {
        label: &'static str,
        expected: usize,
        actual: usize,
    },

    #[error("invalid stock package magic: expected 42 06 01 F5, got {0}")]
    InvalidMagic(String),

    #[error("stock package SHA-256 mismatch: expected {expected}, got {actual}")]
    StockPackageShaMismatch { expected: String, actual: String },

    #[error("header reversed-32B consistency check failed (0x220..0x240 != rev(0x00..0x20))")]
    HeaderReversedFieldMismatch,

    #[error("key material JSON error: {0}")]
    InvalidKeyJson(String),

    #[error("The key does not fit Nikon's C 3.01 package. Check the key file.")]
    KeyDigestMismatch,

    #[error("stock package LCG tail mismatch (header 0x254..0x260)")]
    StockLcgTailMismatch,

    #[error("stock body SHA-256 mismatch after decoding")]
    StockBodyShaMismatch,

    #[error("invalid container structure: {0}")]
    InvalidContainer(String),

    #[error("component CRC-16/XMODEM failed for {name} (residue 0x{residue:04X})")]
    ComponentCrcFailed { name: String, residue: u16 },

    #[error("whole-body CRC-16/XMODEM failed (residue 0x{residue:04X})")]
    BodyCrcFailed { residue: u16 },

    #[error("stock EG component mismatch: {0}")]
    StockEgMismatch(String),

    #[error("invalid candidate EG: {0}")]
    InvalidCandidateEg(String),

    #[error("invalid version string '{0}': expected 8-character XX.YY.ZZ format (e.g. 03.01.05)")]
    InvalidVersion(String),

    #[error("incoherent candidate EG version strings across the 3 sites: {0}")]
    IncoherentVersionSites(String),

    #[error("repack verification failed: {0}")]
    VerificationFailed(String),

    #[error("refusing to overwrite existing file or non-empty output directory: {0}")]
    RefusingOverwrite(PathBuf),

    #[error("unsupported file format or size ({actual} bytes) for inspection: {path}")]
    UnsupportedInspectFile { path: PathBuf, actual: u64 },

    #[error("SD card root contains existing Z_F_????.BIN file(s); a backup directory is required before modifying the card")]
    SdBackupRequired,

    #[error("refusing to stage onto unsafe or system path: {0}")]
    UnsafeSdRoot(PathBuf),

    #[error("SD staging failed: {0}")]
    SdStagingFailed(String),

    #[error("embedded mod library error: {0}")]
    ModLibrary(String),

    #[error("invalid mod feature selection: {0}")]
    ModSelection(String),
}
