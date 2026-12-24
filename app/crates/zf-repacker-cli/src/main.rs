use std::path::PathBuf;
use std::process::ExitCode;

use clap::{Args, Parser, Subcommand};
use zf_repacker_core::crypto::{validate_key_materials, KeyMaterialInput};
use zf_repacker_core::eg::VersionMode;
use zf_repacker_core::inspect::{inspect_path, InspectReport};
use zf_repacker_core::modlib::{
    all_bank_ids, build_banks, build_eg_from_stock_eg_with_progress, embedded_library_info,
    verify_embedded_library, verify_pair, AfModelSelection, BankBuildRequest, KeylessEgRequest,
    ModBuildMode, VerifyPairRequest, AF_BANK_ID,
};
use zf_repacker_core::repack::{repack_package, RepackRequest};
use zf_repacker_core::sd::{inspect_sd_root, stage_package_to_sd, StageSdRequest};

#[derive(Parser)]
#[command(
    name = "zf-repacker",
    version,
    about = "Nikon Zf C 3.01 firmware package repacker, bank mod builder, pair verifier, and SD checker (PACKAGED_INTERNAL_INTEGRITY_ONLY)"
)]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Args, Debug, Clone)]
struct KeyArgs {
    /// Path to 107,819,653-byte XOR body stream (requires --k8; mutually exclusive with --key-json)
    #[arg(long, conflicts_with = "key_json", requires = "k8")]
    stream: Option<PathBuf>,

    /// Path to 8-byte K8 digest suffix (requires --stream; mutually exclusive with --key-json)
    #[arg(long, conflicts_with = "key_json", requires = "stream")]
    k8: Option<PathBuf>,

    /// Path to key JSON containing aes_key, ctr_iv, and digest_suffix (in-memory AES-256-CTR)
    #[arg(long, conflicts_with_all = ["stream", "k8"])]
    key_json: Option<PathBuf>,
}

impl KeyArgs {
    fn into_optional_input(self) -> Result<Option<KeyMaterialInput>, String> {
        match (self.stream, self.k8, self.key_json) {
            (Some(stream_path), Some(k8_path), None) => Ok(Some(KeyMaterialInput::StreamAndK8 {
                stream_path,
                k8_path,
            })),
            (None, None, Some(json_path)) => Ok(Some(KeyMaterialInput::KeyJson { json_path })),
            (None, None, None) => Ok(None),
            _ => Err("provide either (--stream and --k8) or --key-json".to_string()),
        }
    }
}

#[derive(Subcommand)]
enum Commands {
    /// Repack a candidate EG image into a Zf C 3.01 package with full integrity verification
    Repack {
        /// Path to official stock Nikon Zf C 3.01 Z_f_0301.bin
        #[arg(long)]
        stock: PathBuf,

        /// Path to candidate EG image (79,144,343 B with CRC or 79,144,341 B payload only)
        #[arg(long)]
        eg: PathBuf,

        #[command(flatten)]
        keys: KeyArgs,

        /// Optional target version in XX.YY.ZZ format (updates all 3 EG sites coherently).
        /// If omitted, keeps the candidate EG's existing coherent version.
        #[arg(long)]
        version: Option<String>,

        /// New or empty output directory (refuses to overwrite existing files or non-empty dirs)
        #[arg(long)]
        output: PathBuf,

        /// Tolerate and recompute an invalid candidate EG CRC-16/XMODEM instead of aborting
        #[arg(long)]
        fix_eg_crc: bool,

        /// Print final receipt as JSON on stdout
        #[arg(long)]
        json: bool,
    },

    /// Inspect any Zf .bin package or .eg.bin/.bi image (optionally decrypting with key material)
    Inspect {
        /// Path to .bin package or .eg.bin/.bi image
        path: PathBuf,

        #[command(flatten)]
        keys: KeyArgs,

        /// Output inspection report as JSON
        #[arg(long)]
        json: bool,
    },

    /// Independently verify a (stock, candidate) Z_f_0301.bin pair (Z8 v0.4.0 verify.py parity)
    VerifyPair {
        /// Path to official stock Nikon Zf C 3.01 Z_f_0301.bin
        #[arg(long)]
        stock: PathBuf,

        /// Path to candidate Z_f_0301.bin to verify
        #[arg(long)]
        candidate: PathBuf,

        #[command(flatten)]
        keys: KeyArgs,

        /// Verify against all 8 selectable banks (full 33-feature release)
        #[arg(long, conflicts_with_all = ["banks", "minimum"])]
        all: bool,

        /// Verify against Minimum Mod (base-essentials alone)
        #[arg(long, conflicts_with_all = ["banks", "all"])]
        minimum: bool,

        /// Comma-separated bank IDs to verify against (base-essentials is always implied)
        #[arg(long, conflicts_with_all = ["all", "minimum"], value_delimiter = ',')]
        banks: Option<Vec<String>>,

        /// Optional AF model variant overrides (e.g. bird=v3_cal,vehicle=cal)
        #[arg(long)]
        af: Option<String>,

        /// Wi-Fi region the candidate must hold: 4-6, 1-3, 20-22, 17-19, 25, 23-24, 8-10, 14-16 or 7
        #[arg(long)]
        wifi_region: Option<String>,

        /// Expected target EG version in XX.YY.ZZ format
        #[arg(long)]
        version: Option<String>,

        /// Print verification report as JSON on stdout
        #[arg(long)]
        json: bool,
    },

    /// Read-only inspection of an SD card or folder root for Z_F_????.BIN files and ._* sidecars
    CheckSd {
        /// Path to SD card mount point or directory
        dir: PathBuf,

        /// Output SD root report as JSON
        #[arg(long)]
        json: bool,
    },

    /// Safely deploy a verified Z_f_0301.bin package to an SD card root (backs up existing .BINs, cleans ._Z_f_* sidecars, verifies readback SHA-256)
    StageSd {
        /// Path to verified Z_f_0301.bin package (107,820,261 B)
        #[arg(long)]
        package: PathBuf,

        /// Path to mounted SD card root directory
        #[arg(long)]
        sd_root: PathBuf,

        /// Local backup directory (required if any Z_F_????.BIN already exists on the SD card; also stores sd-staging-receipt.json)
        #[arg(long)]
        backup_dir: Option<PathBuf>,

        /// Output staging receipt as JSON
        #[arg(long)]
        json: bool,
    },

    /// Build Nikon Zf C 3.01 modded firmware directly from the embedded ZFMLIB02 library
    Mods {
        #[command(subcommand)]
        command: ModsCommands,
    },

    /// Keylessly build a CRC-16-sealed zf-mods EG image from a plaintext C 3.01 EG or 128 MiB NOR backup, stock or with mods (for USB SAPP flashing)
    BuildEg {
        /// Starting file: C 3.01 EG (eg2110_030100.bi), EG payload, or 128 MiB NOR dump (nor-full-128m.bin).
        /// It may already hold mods from anyone: Nikon's original is then rebuilt from it and proven by its SHA-256
        #[arg(long)]
        stock_eg: PathBuf,

        /// Leave AF models in the starting file that are not from zf-mods as they are, instead of
        /// overwriting them with the selected ones
        #[arg(long)]
        keep_unknown_models: bool,

        /// Comma-separated bank IDs, "all" (default: all banks + base-essentials), or "minimum" (base-essentials only)
        #[arg(long, default_value = "all")]
        banks: String,

        /// Optional per-slot AF model variant overrides (e.g. bird=v4,auto_animal=v2)
        #[arg(long)]
        af: Option<String>,

        /// Wi-Fi region to write: 4-6, 1-3, 20-22, 17-19, 25, 23-24, 8-10, 14-16 or 7 (default: keep the camera's own)
        #[arg(long)]
        wifi_region: Option<String>,

        /// Target EG version in XX.YY.ZZ format (default: 03.01.00)
        #[arg(long, default_value = "03.01.00")]
        version: String,

        /// Output .eg.bin file path (79,144,343 B with CRC-16)
        #[arg(long = "out", alias = "output")]
        out: PathBuf,

        /// Print final receipt as JSON on stdout
        #[arg(long)]
        json: bool,
    },

    /// Cryptographically validate user-supplied key material against stock Z_f_0301.bin without embedding any keys (outputs KEY FAIL if any one key fails)
    ValidateKey {
        /// Path to official stock Nikon Zf C 3.01 Z_f_0301.bin
        #[arg(long)]
        stock: PathBuf,

        /// Path(s) to key JSON containing aes_key, ctr_iv, and digest_suffix (may be repeated)
        #[arg(long = "key-json")]
        key_json: Vec<PathBuf>,

        /// Path to 107,819,653-byte XOR body stream (requires --k8)
        #[arg(long, requires = "k8")]
        stream: Option<PathBuf>,

        /// Path to 8-byte K8 digest suffix (requires --stream)
        #[arg(long, requires = "stream")]
        k8: Option<PathBuf>,

        /// Print validation report as JSON on stdout
        #[arg(long)]
        json: bool,
    },
}

#[derive(Subcommand)]
enum ModsCommands {
    /// Show embedded ZFMLIB02 library metadata, official hashes, banks, AF slots, and anti-requisite modules
    Info {
        /// Output library metadata as JSON
        #[arg(long)]
        json: bool,
    },

    /// List the mandatory Minimum Mod base and all 8 zero-conflict selectable feature banks
    Banks {
        /// Output bank descriptors as JSON
        #[arg(long)]
        json: bool,
    },

    /// List all 7 EXPEED 7 AF model NOR slots and their 16 embedded variants (+ stock)
    AfModels {
        /// Output AF slot/variant descriptors as JSON
        #[arg(long)]
        json: bool,
    },

    /// List all 33 embedded features with their parent bank
    List {
        /// Output feature descriptors as JSON
        #[arg(long)]
        json: bool,
    },

    /// Decompress and SHA-256 verify library.json, all 8 JSON banks, all 64 glue masks, all 16 AF variants, and 256-combo orthogonality
    Verify {
        /// Output verification steps as JSON
        #[arg(long)]
        json: bool,
    },

    /// Build a modded Z_f_0301.bin (any of 256 grouped bank combinations + 16 AF variants; requires key material)
    Build {
        /// Path to official stock Nikon Zf C 3.01 Z_f_0301.bin
        #[arg(long)]
        stock: PathBuf,

        /// Build all banks (base-essentials + all 8 selectable banks = full 33-feature release)
        #[arg(long, conflicts_with_all = ["banks", "minimum"])]
        all: bool,

        /// Build Minimum Mod (mandatory base-essentials alone: 10 features incl. Fenestra, glue mask 0)
        #[arg(long, conflicts_with_all = ["banks", "all"])]
        minimum: bool,

        /// Comma-separated selectable bank IDs (base-essentials is always included automatically; pass "" or "base-essentials" for Minimum Mod)
        #[arg(long, conflicts_with_all = ["all", "minimum"], value_delimiter = ',')]
        banks: Option<Vec<String>>,

        /// Per-slot AF model variant overrides (e.g. bird=v3_cal,vehicle=cal,auto_animal=v1)
        #[arg(long)]
        af: Option<String>,

        /// Wi-Fi region to write: 4-6, 1-3, 20-22, 17-19, 25, 23-24, 8-10, 14-16 or 7 (default: keep the camera's own)
        #[arg(long)]
        wifi_region: Option<String>,

        /// Target EG version in XX.YY.ZZ format (default: 03.01.02)
        #[arg(long, default_value = "03.01.02")]
        version: String,

        #[command(flatten)]
        keys: Box<KeyArgs>,

        /// Also emit the patched eg2110_XXYYZZ.eg.bin alongside Z_f_0301.bin (requires key material)
        #[arg(long)]
        emit_eg: bool,

        /// New or empty output directory (refuses to overwrite existing files or non-empty dirs)
        #[arg(long = "out", alias = "output")]
        out: PathBuf,

        /// Print final receipt as JSON on stdout
        #[arg(long)]
        json: bool,
    },
}

fn main() -> ExitCode {
    let cli = Cli::parse();
    match run(cli) {
        Ok(()) => ExitCode::SUCCESS,
        Err(msg) => {
            eprintln!("ERROR: {msg}");
            ExitCode::FAILURE
        }
    }
}

fn run(cli: Cli) -> Result<(), String> {
    match cli.command {
        Commands::Repack {
            stock,
            eg,
            keys,
            version,
            output,
            fix_eg_crc,
            json,
        } => {
            let key_material = keys
                .into_optional_input()?
                .ok_or_else(|| "key material required: pass (--stream and --k8) or --key-json".to_string())?;
            let version_mode = match version {
                Some(v) => VersionMode::SetCoherent(v),
                None => VersionMode::KeepExisting,
            };
            let req = RepackRequest {
                stock_package_path: stock,
                candidate_eg_path: eg,
                key_material,
                version_mode,
                output_dir: output,
                fix_eg_crc,
            };
            let res = repack_package(&req, |ev| {
                if !json {
                    eprintln!("[{}/{}] {}: {}", ev.step, ev.total_steps, ev.title, ev.detail);
                }
            })
            .map_err(|e| e.to_string())?;

            if json {
                let s = serde_json::to_string_pretty(&res.receipt).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("STATUS: {}", res.receipt.status);
                println!("Package: {} (SHA-256: {})", res.package_path.display(), res.receipt.outputs.package.sha256);
                println!("EG:      {} (SHA-256: {})", res.eg_path.display(), res.receipt.outputs.eg.sha256);
                println!("Receipt: {}", res.receipt_path.display());
                println!("Version: {} (label {})", res.receipt.candidate_version, res.receipt.directory_label);
                if res.receipt.eg_crc_repaired {
                    println!("Repaired: Candidate EG CRC-16/XMODEM was recomputed (--fix-eg-crc).");
                }
                println!("Notice:  No vendor outer RSA signature applied; local integrity check only.");
            }
            Ok(())
        }
        Commands::Inspect { path, keys, json } => {
            let key_opt = keys.into_optional_input()?;
            let report = inspect_path(&path, key_opt.as_ref()).map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&report).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                print_inspect_human(&report);
            }
            Ok(())
        }
        Commands::VerifyPair {
            stock,
            candidate,
            keys,
            all,
            minimum,
            banks,
            af,
            wifi_region,
            version,
            json,
        } => {
            let key_opt = keys.into_optional_input()?;
            let expected_banks = if all {
                Some(all_bank_ids().map_err(|e| e.to_string())?)
            } else if minimum {
                Some(Vec::new())
            } else {
                banks.map(|list| {
                    list.into_iter()
                        .map(|s| s.trim().to_string())
                        .filter(|s| !s.is_empty())
                        .collect()
                })
            };
            let expected_af_selection = match af {
                Some(ref spec) => Some(AfModelSelection::parse_overrides(spec).map_err(|e| e.to_string())?),
                None => None,
            };
            let report = verify_pair(&VerifyPairRequest {
                stock_package_path: stock,
                candidate_package_path: candidate,
                key_material: key_opt,
                expected_banks,
                expected_af_selection,
                expected_wifi_region: wifi_region,
                expected_version: version,
            })
            .map_err(|e| e.to_string())?;

            if json {
                let s = serde_json::to_string_pretty(&report).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("PAIR VERIFICATION: {}", if report.passed { "PASS" } else { "FAIL" });
                println!("  Mode:                 {}", if report.decrypted_verification { "Full decrypted (with key)" } else { "Ciphertext XOR (stock-only)" });
                println!("  Stock SHA-256:        {}", report.stock_package_sha256);
                println!("  Candidate SHA-256:    {}", report.candidate_package_sha256);
                if let Some(ref eg_sha) = report.candidate_eg_sha256 {
                    println!("  Candidate EG SHA-256: {eg_sha}");
                }
                if let Some(ref ver) = report.target_version {
                    println!("  Version:              {ver} ({})", report.directory_label.as_deref().unwrap_or("-"));
                }
                if let Some(ref b) = report.selected_banks {
                    println!(
                        "  Banks:                {} (glue_mask={}, w2={})",
                        b.join(", "),
                        report.glue_mask.unwrap_or(0),
                        report.effective_w2_end.as_deref().unwrap_or("-")
                    );
                }
                println!("  Other 4 modules intact:      {}", report.other_modules_preserved);
                println!("  Non-patch EG bytes intact:   {} (unexpected_diff_bytes={})", report.all_non_patch_eg_bytes_preserved, report.unexpected_diff_bytes);
                if let Some(m) = report.expected_patch_bytes_matched {
                    println!("  Expected patch bytes match:  {m} ({} accounted bytes)", report.accounted_eg_patch_bytes);
                }
                if let Some(om) = report.official_hash_matched {
                    println!("  Official hash match:         {om}");
                }
                for st in &report.steps {
                    println!("  [{}] PASS {} | {}", st.step, st.name, st.detail);
                }
            }
            Ok(())
        }
        Commands::CheckSd { dir, json } => {
            let report = inspect_sd_root(&dir).map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&report).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("SD Root (READ-ONLY): {}", report.root_path);
                if report.matched_zf_packages.is_empty() {
                    println!("  Matched Z_F_????.BIN files: (none)");
                } else {
                    println!("  Matched Z_F_????.BIN files:");
                    for pkg in &report.matched_zf_packages {
                        println!(
                            "    - {} | {} B | magic={} | lcg_tail={} | stock={} | SHA-256 {}",
                            pkg.file_name,
                            pkg.bytes,
                            pkg.magic_ok,
                            pkg.lcg_tail_ok,
                            pkg.is_stock_c301,
                            pkg.sha256
                        );
                    }
                }
                if !report.other_bin_files.is_empty() {
                    println!("  Other .BIN files: {}", report.other_bin_files.join(", "));
                }
                if !report.appledouble_sidecars.is_empty() {
                    println!("  macOS ._* sidecars: {}", report.appledouble_sidecars.join(", "));
                }
                for w in &report.warnings {
                    println!("  WARNING: {w}");
                }
            }
            Ok(())
        }
        Commands::StageSd {
            package,
            sd_root,
            backup_dir,
            json,
        } => {
            let req = StageSdRequest {
                package_path: package,
                sd_root,
                backup_dir,
            };
            let res = stage_package_to_sd(&req).map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&res.receipt).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("STATUS:   {}", res.receipt.status);
                println!("Deployed: {} ({} B)", res.deployed_path.display(), res.receipt.deployed_bytes);
                println!("Readback: SHA-256 {} (MATCHES SOURCE)", res.receipt.deployed_readback_sha256);
                if !res.receipt.backed_up_files.is_empty() {
                    println!("Backed up existing SD files (SHA-256 verified):");
                    for bk in &res.receipt.backed_up_files {
                        println!("  - {} -> {} ({})", bk.original_name, bk.backup_path, bk.backup_sha256);
                    }
                }
                if !res.receipt.removed_appledouble_sidecars.is_empty() {
                    println!("Cleaned AppleDouble sidecars: {}", res.receipt.removed_appledouble_sidecars.join(", "));
                }
                println!("Receipt:  {}", res.receipt_path.display());
                println!("Reminder: Safely eject the SD card and disconnect any USB cable from the Zf before opening Setup -> Firmware version.");
            }
            Ok(())
        }
        Commands::Mods { command } => run_mods(command),
        Commands::BuildEg {
            stock_eg,
            keep_unknown_models,
            banks,
            af,
            wifi_region,
            version,
            out,
            json,
        } => {
            let trimmed = banks.trim();
            let selected_banks = if trimmed.eq_ignore_ascii_case("all") {
                all_bank_ids().map_err(|e| e.to_string())?
            } else if trimmed.eq_ignore_ascii_case("minimum")
                || trimmed.eq_ignore_ascii_case("base-essentials")
                || trimmed.is_empty()
            {
                Vec::new()
            } else {
                trimmed
                    .split(',')
                    .map(|s| s.trim().to_string())
                    .filter(|s| !s.is_empty())
                    .collect()
            };
            let af_selection = match af {
                Some(spec) if !spec.trim().is_empty() => {
                    AfModelSelection::parse_overrides(&spec).map_err(|e| e.to_string())?
                }
                _ => AfModelSelection::default_recommended(),
            };
            let receipt = build_eg_from_stock_eg_with_progress(
                &KeylessEgRequest {
                    stock_eg_path: stock_eg,
                    keep_unknown_models,
                    selected_banks,
                    af_selection,
                    wifi_region,
                    target_version: version,
                    output_eg_path: out,
                },
                |step, total, _label| {
                    let pct = (step as f64) * 100.0 / (total.max(1) as f64);
                    eprintln!(
                        "[PROGRESS phase=build done={step} total={total} pct={pct:.2} detail=steps]"
                    );
                },
            )
            .map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&receipt).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("Built keyless zf-mods EG ({}):", zf_repacker_core::modlib::RELEASE);
                if receipt.started_from_modded {
                    if receipt.unrestored_models.is_empty() {
                        println!("  Start:    modded file, Nikon's original rebuilt and proven");
                    } else {
                        println!("  Start:    modded file, everything except an AF model rebuilt and proven");
                    }
                    for name in &receipt.unknown_models {
                        let action = if receipt.unknown_models_kept { "left as it is" } else { "overwritten" };
                        println!("  Warning:  AF model not from zf-mods, {action}: {name}");
                    }
                }
                println!("  File:     {}", receipt.output_eg_path.display());
                println!("  Version:  Ver.{}", receipt.target_version);
                println!(
                    "  Features: {} ({} records, {} B)",
                    receipt.feature_count,
                    receipt.total_records_applied,
                    receipt.total_bytes_patched
                );
                println!(
                    "  Checked:  {} changed places, the code around them and {} hooks",
                    receipt.check.places, receipt.check.hooks
                );
                println!("  W2 end:   {} (glue mask {})", receipt.w2_end, receipt.glue_mask);
                println!("  EG SHA:   {} (CRC16 {})", receipt.eg_full_sha256, receipt.eg_crc16);
            }
            Ok(())
        }
        Commands::ValidateKey {
            stock,
            key_json,
            stream,
            k8,
            json,
        } => {
            let mut inputs = Vec::new();
            for json_path in key_json {
                inputs.push(KeyMaterialInput::KeyJson { json_path });
            }
            if let (Some(stream_path), Some(k8_path)) = (stream, k8) {
                inputs.push(KeyMaterialInput::StreamAndK8 {
                    stream_path,
                    k8_path,
                });
            }
            if inputs.is_empty() {
                return Err(
                    "KEY FAIL: provide --key-json <FILE> and/or (--stream <FILE> --k8 <FILE>)"
                        .to_string(),
                );
            }
            let report =
                validate_key_materials(&inputs, &stock).map_err(|e| format!("KEY FAIL: {e}"))?;
            if json {
                let s = serde_json::to_string_pretty(&report).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("{}", report.status);
                for (idx, res) in report.results.iter().enumerate() {
                    println!(
                        "  [{}] {} ({:?})",
                        idx + 1,
                        res.status,
                        res.mode
                    );
                    for chk in &res.checks {
                        let tag = if chk.passed { "PASS" } else { "FAIL" };
                        println!("      - [{tag}] {}: {}", chk.key_name, chk.detail);
                    }
                }
            }
            if report.passed {
                Ok(())
            } else {
                Err("KEY FAIL: one or more keys failed cryptographic validation".to_string())
            }
        }
    }
}

fn run_mods(command: ModsCommands) -> Result<(), String> {
    match command {
        ModsCommands::Info { json } => {
            let info = embedded_library_info().map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&info).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("Embedded zf-mods Library (ZFMLIB02): {}", zf_repacker_core::modlib::RELEASE);
                let opt_banks = info.banks.len().saturating_sub(1);
                let total_combos = 1usize << opt_banks;
                println!(
                    "  Banks:           {} (1 mandatory base '{}' + {} selectable = {} zero-conflict combos)",
                    info.banks.len(),
                    info.base_bank_id,
                    opt_banks,
                    total_combos
                );
                println!("  AF Model Slots:  {} ({} embedded variants + stock)", info.af_slots.len(), info.af_slots.iter().flat_map(|s| s.variants.iter()).filter(|v| !v.is_stock).count());
                println!("  Features:        {}", info.features.len());
                println!("  Index SHA-256:   {}", info.index_sha256);
                println!("  Stock Package:   {}", info.stock_package_sha256);
                println!("  Stock EG:        {}", info.stock_eg_sha256);
                println!("  Official Full-Release Versions:");
                for (ver, hashes) in &info.official_versions {
                    println!("    {ver}:");
                    println!("      Package SHA-256: {}", hashes.package_sha256);
                    println!("      EG SHA-256:      {}", hashes.eg_sha256);
                }
                if !info.antirequisite_modules.is_empty() {
                    println!("  Anti-requisite SD card modules:");
                    for (wlm, fid) in &info.antirequisite_modules {
                        println!("    - {wlm} (duplicates {fid})");
                    }
                }
            }
            Ok(())
        }
        ModsCommands::Banks { json } => {
            let info = embedded_library_info().map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&info.banks).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                let opt_banks = info.banks.len().saturating_sub(1);
                let total_combos = 1usize << opt_banks;
                println!(
                    "Embedded zf-mods {} Banks (Minimum Base + {} Selectable = {} zero-conflict combinations):",
                    zf_repacker_core::modlib::RELEASE, opt_banks, total_combos
                );
                for (i, b) in info.banks.iter().enumerate() {
                    let role = if b.required {
                        "REQUIRED BASE".to_string()
                    } else if let Some(bit) = b.glue_bit {
                        format!("SELECTABLE (glue bit {bit})")
                    } else {
                        "SELECTABLE (pure additive)".to_string()
                    };
                    let fids: Vec<&str> = b.features.iter().map(|f| f.id.as_str()).collect();
                    println!(
                        "  {}. {:18} | {:26} | {:2} feat | {:4} rec | {:9} B | w2=0x{:X}",
                        i + 1,
                        b.id,
                        role,
                        b.features.len(),
                        b.invariant_records,
                        b.invariant_bytes,
                        b.w2_max
                    );
                    println!("     {} — {}", b.name, b.tagline);
                    println!("     Features: {}", fids.join(", "));
                }
            }
            Ok(())
        }
        ModsCommands::AfModels { json } => {
            let info = embedded_library_info().map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&info.af_slots).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("Embedded EXPEED 7 AF Model Slots ({} NOR slots):", info.af_slots.len());
                for s in &info.af_slots {
                    println!(
                        "  [{}] {} | {} | {} | NOR 0x{:X} | default={}",
                        s.id, s.name, s.engine, s.input_size, s.nor_va, s.default_variant
                    );
                    for v in &s.variants {
                        let tag = if v.is_default {
                            " [DEFAULT]"
                        } else if v.is_stock {
                            " [STOCK]"
                        } else {
                            ""
                        };
                        println!(
                            "      - {:11}{tag} : {} ({} B) — {}",
                            v.id, v.label, v.bytes_patched, v.strengths
                        );
                        if !v.source_repo.is_empty() {
                            println!("          Source: {} ({})", v.source_author, v.source_repo);
                        }
                    }
                }
            }
            Ok(())
        }
        ModsCommands::List { json } => {
            let info = embedded_library_info().map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&info.features).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("Embedded zf-mods {} features ({} total):", zf_repacker_core::modlib::RELEASE, info.features.len());
                for (i, f) in info.features.iter().enumerate() {
                    println!(
                        "  {:2}. {:18} | bank={:17} | {:19} | {:4} rec | {:9} B | {}",
                        i + 1,
                        f.id,
                        f.bank_id,
                        f.category.label(),
                        f.records,
                        f.bytes,
                        f.title
                    );
                }
            }
            Ok(())
        }
        ModsCommands::Verify { json } => {
            let steps = verify_embedded_library().map_err(|e| e.to_string())?;
            if json {
                let s = serde_json::to_string_pretty(&steps).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                for st in &steps {
                    let status = if st.passed { "PASS" } else { "FAIL" };
                    if let Some(ref sha) = st.sha256 {
                        println!(
                            "[{:2}/{}] {status} {:30} | {} | SHA-256 {}",
                            st.step,
                            steps.len(),
                            st.name,
                            st.detail,
                            sha
                        );
                    } else {
                        println!(
                            "[{:2}/{}] {status} {:30} | {}",
                            st.step,
                            steps.len(),
                            st.name,
                            st.detail
                        );
                    }
                }
            }
            Ok(())
        }
        ModsCommands::Build {
            stock,
            all,
            minimum,
            banks,
            af,
            wifi_region,
            version,
            keys,
            emit_eg,
            out,
            json,
        } => {
            if !all && !minimum && banks.is_none() {
                return Err("specify --all, --minimum, or --banks <id1,id2,...>".to_string());
            }
            let info = embedded_library_info().map_err(|e| e.to_string())?;

            let af_selection = match af {
                Some(ref spec) => AfModelSelection::parse_overrides(spec).map_err(|e| e.to_string())?,
                None => AfModelSelection::default_recommended(),
            };

            let mut selected_banks = if all {
                all_bank_ids().map_err(|e| e.to_string())?
            } else if minimum {
                Vec::new()
            } else {
                banks
                    .unwrap_or_default()
                    .into_iter()
                    .map(|s| s.trim().to_string())
                    .filter(|s| !s.is_empty())
                    .collect()
            };

            // If user explicitly passed --af overrides with non-stock slots alongside --banks/--minimum,
            // auto-include af-models bank so the requested AF variants take effect cleanly.
            if af.is_some()
                && af_selection.any_non_stock()
                && !selected_banks.iter().any(|b| b == AF_BANK_ID)
            {
                selected_banks.push(AF_BANK_ID.to_string());
            }

            let key_material = keys.into_optional_input()?.ok_or_else(|| {
                "key material required for all SD-card firmware mod builds: pass --key-json or (--stream and --k8). Only the NLoader USB SAPP route runs without a key.".to_string()
            })?;

            let req = BankBuildRequest {
                stock_package_path: stock,
                mode: ModBuildMode::CustomWithKey,
                target_version: version,
                selected_banks,
                af_selection,
                wifi_region,
                key_material: Some(key_material),
                emit_eg,
                output_dir: out,
            };

            let receipt = build_banks(&req, |ev| {
                if !json {
                    eprintln!("[{}/{}] {}: {}", ev.step, ev.total_steps, ev.title, ev.detail);
                }
            })
            .map_err(|e| e.to_string())?;

            if json {
                let s = serde_json::to_string_pretty(&receipt).map_err(|e| e.to_string())?;
                println!("{s}");
            } else {
                println!("STATUS:   {}", receipt.status);
                println!(
                    "Library:  {} | Mode: {:?} | Version: {} ({})",
                    zf_repacker_core::modlib::RELEASE, receipt.mode, receipt.target_version, receipt.directory_label
                );
                println!(
                    "Banks:    {} (glue_mask={}, w2={})",
                    receipt.selected_banks.join(", "),
                    receipt.glue_mask,
                    receipt.effective_w2_end
                );
                if let Some(ref af_sel) = receipt.af_selection {
                    let pairs: Vec<String> = af_sel
                        .slots
                        .iter()
                        .map(|(k, v)| format!("{k}={v}"))
                        .collect();
                    println!("AF Slots: {}", pairs.join(", "));
                }
                println!(
                    "Features: {}/{} resolved ({} records, {} bytes patched)",
                    receipt.resolved_features.len(),
                    info.features.len(),
                    receipt.total_records_applied,
                    receipt.total_bytes_patched
                );
                println!(
                    "Package:  {} (SHA-256: {})",
                    receipt.output_package_path.display(),
                    receipt.package_sha256
                );
                if let (Some(ref eg_path), Some(ref eg_sha)) =
                    (&receipt.output_eg_path, &receipt.eg_sha256)
                {
                    println!("EG:       {} (SHA-256: {})", eg_path.display(), eg_sha);
                } else if let Some(ref eg_sha) = receipt.eg_sha256 {
                    println!("EG SHA:   {eg_sha}");
                }
                if let Some(matched) = receipt.official_hash_matched {
                    println!("Official: RELEASE-HASHES match = {matched}");
                }
                println!(
                    "Verified: stock_unchanged={}, other_4_modules_intact={}, non_patch_eg_intact={}",
                    receipt.input_unchanged_during_build,
                    receipt.other_modules_preserved,
                    receipt.all_non_patch_eg_bytes_preserved
                );
                println!("Hashes:   {}", receipt.sha256sums_path.display());
                println!("Receipt:  {}", receipt.receipt_path.display());
                if !receipt.antirequisite_warnings.is_empty() {
                    println!("SD Card Anti-requisites:");
                    for w in &receipt.antirequisite_warnings {
                        println!("  - {w}");
                    }
                }
                println!("Notice:   No vendor outer RSA signature applied; local integrity check only.");
            }
            Ok(())
        }
    }
}

fn print_inspect_human(report: &InspectReport) {
    match report {
        InspectReport::Package {
            file_name,
            header,
            decrypted,
            decrypt_error,
        } => {
            println!("Package: {file_name}");
            println!("  Size:          {} B (expected 107,820,261: {})", header.file_size, header.expected_size_ok);
            println!("  Magic:         {} (valid: {})", header.magic_hex, header.magic_ok);
            println!("  SHA-256:       {}", header.sha256);
            println!("  Stock C 3.01:  {}", header.is_stock_c301);
            println!("  Rev-32B field: {}", header.header_reversed_32b_ok);
            println!("  Header SHA-1:  {}", header.header_digest_hex);
            println!(
                "  LCG Tail:      stored={} computed={} match={}",
                header.stored_lcg_tail_hex, header.computed_lcg_tail_hex, header.lcg_tail_ok
            );
            if let Some(err) = decrypt_error {
                println!("  Decrypt error: {err}");
            }
            if let Some(dec) = decrypted {
                println!("  SHA1(body||K8): {} (computed {})", dec.k8_digest_ok, dec.computed_digest_hex);
                println!("  Body SHA-256:   {}", dec.body.sha256);
                println!("  Body CRC-16:    {} (residue 0x{:04X})", dec.body.whole_body_crc16_ok, dec.body.whole_body_crc16_residue);
                println!("  Components ({}):", dec.body.component_count);
                for c in &dec.body.components {
                    println!(
                        "    [{}] {:16} body=0x{:08X} pkg=0x{:08X} size={:10} crc_ok={} sha256={}",
                        c.index, c.name, c.plaintext_body_offset, c.encrypted_package_offset, c.bytes_with_crc, c.crc16_ok, c.sha256_with_crc
                    );
                }
                if let Some(eg) = &dec.eg {
                    println!("  Inner EG coherent version: {:?}", eg.coherent_version);
                    for s in &eg.version_sites {
                        println!("    {} ({}) -> {:?}", s.offset_hex, s.role, s.raw_text);
                    }
                }
            }
        }
        InspectReport::Eg { file_name, eg } => {
            println!("EG Firmware Image: {file_name}");
            println!("  Size:        {} B (has_crc={})", eg.file_size, eg.has_crc);
            println!("  CRC-16 OK:   {} (residue={:?})", eg.crc16_ok, eg.crc16_residue.map(|r| format!("0x{r:04X}")));
            println!("  SHA-256:     {} (with CRC)", eg.sha256_with_crc);
            println!("  Payload SHA: {}", eg.payload_sha256);
            println!("  Stock EG:    {}", eg.is_stock_eg);
            println!("  Coherent:    {:?}", eg.coherent_version);
            for s in &eg.version_sites {
                println!("    {} ({}, {}) -> {:?}", s.offset_hex, s.va_or_lma, s.role, s.raw_text);
            }
        }
    }
}
