#![forbid(unsafe_code)]
use chronorule_rules::{CLAIM_LIMIT, DATA_LIMIT, Outcome, Program, SPEC_LIMIT};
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
        (Some("run"), 6) | (Some("verify"), 7)
    ) {
        return Err("usage: crule run RULE CSV ID ON CUT | crule verify RULE CSV ID ON CUT CLAIM");
    }
    let spec = String::from_utf8(read(&a[1], SPEC_LIMIT)?).map_err(|_| "syntax")?;
    let program = Program::compile(&spec)?;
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
