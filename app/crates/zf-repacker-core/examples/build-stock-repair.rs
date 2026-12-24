//! Maintainer tool: write `app/embedded/stock-repair.zlib`. Needed again only if the AF models of the
//! mod library change. It takes one published file that the library offers for each AF model.
//!
//!     cargo run --release -p zf-repacker-core --example build-stock-repair -- \\
//!         eg2110_030100.bi embedded/stock-repair.zlib PCNNP700.BIN PCNNP740.BIN PCNNP744_V4.BIN \\
//!         PCNNP750.BIN PCNNP754.BIN QDATA_ANI_V2.BIN QDATA_VEH_V2.BIN
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [stock, out, models @ ..] = args.as_slice() else {
        return Err("usage: build-stock-repair STOCK_EG OUTPUT PUBLISHED_MODEL.BIN ...".into());
    };
    let models = models.iter().map(std::fs::read).collect::<Result<Vec<_>, _>>()?;
    let data = zf_repacker_core::stock_repair::build_repair_data(&std::fs::read(stock)?, &models)?;
    std::fs::write(out, &data)?;
    println!("{out}: {} bytes", data.len());
    Ok(())
}
