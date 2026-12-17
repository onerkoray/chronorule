#![forbid(unsafe_code)]
use chronorule_registry::{CLAIM_LIMIT, DATA_LIMIT, Outcome, Registry, SPEC_LIMIT};
use std::{
    env,
    fs::File,
    io::{self, Read, Write},
    process::ExitCode,
};
fn read(name: &str, max: usize) -> Outcome<Vec<u8>> {
    let mut buf = Vec::new();
    File::open(name)
        .and_then(|f| f.take(max as u64 + 1).read_to_end(&mut buf))
        .map_err(|_| "io")?;
    if buf.len() > max {
        return Err("too_large");
    }
    Ok(buf)
}
fn run() -> Outcome<()> {
    let a: Vec<_> = env::args().skip(1).collect();
    if !matches!(
        (a.first().map(String::as_str), a.len()),
        (Some("changes"), 2) | (Some("run"), 6) | (Some("verify"), 7)
    ) {
        return Err(
            "usage: crpolicy changes PACKAGE | crpolicy run PACKAGE CSV ID ON CUT | crpolicy verify PACKAGE CSV ID ON CUT CLAIM",
        );
    }
    let spec = String::from_utf8(read(&a[1], SPEC_LIMIT)?).map_err(|_| "syntax")?;
    let program = Registry::parse(&spec)?;
    if a[0] == "changes" {
        return io::stdout()
            .write_all(&program.changes()?)
            .map_err(|_| "io");
    }
    let raw = String::from_utf8(read(&a[2], DATA_LIMIT)?).map_err(|_| "row_format")?;
    let out = if a[0] == "run" {
        program.run(&raw, &a[3], &a[4], &a[5])?
    } else {
        program.verify(&raw, &a[3], &a[4], &a[5], &read(&a[6], CLAIM_LIMIT)?)?;
        b"VERIFIED\n".to_vec()
    };
    io::stdout().write_all(&out).map_err(|_| "io")
}
fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("ERROR {e}");
            ExitCode::from(2)
        }
    }
}
