//! Local, persistent worker. The package is the first frame and cannot be replaced.
#![forbid(unsafe_code)]
use chronorule_sdk::{Engine, MAX_REQUEST, Outcome, SPEC_LIMIT};
use std::{
    io::{self, BufRead, Read, Write},
    process::ExitCode,
};
fn read_frame(r: &mut impl BufRead) -> Outcome<Option<Vec<u8>>> {
    let mut data = Vec::new();
    r.take((MAX_REQUEST + 2) as u64)
        .read_until(b'\n', &mut data)
        .map_err(|_| "io")?;
    if data.is_empty() {
        return Ok(None);
    }
    if data.pop() != Some(b'\n') || data.len() > MAX_REQUEST {
        return Err("request_limit");
    }
    Ok(Some(data))
}
fn write_frame(w: &mut impl Write, data: &[u8]) -> Outcome<()> {
    w.write_all(data.strip_suffix(b"\n").unwrap_or(data))
        .and_then(|_| w.write_all(b"\n"))
        .and_then(|_| w.flush())
        .map_err(|_| "io")
}
fn run() -> Outcome<()> {
    let mut r = io::stdin().lock();
    let mut w = io::stdout().lock();
    let first = read_frame(&mut r)?.ok_or("missing_package")?;
    let spec: String = serde_json::from_slice(&first).map_err(|_| "request_format")?;
    if spec.len() > SPEC_LIMIT {
        return Err("too_large");
    }
    let engine = Engine::compile(&spec)?;
    write_frame(&mut w, engine.info().to_string().as_bytes())?;
    while let Some(frame) = read_frame(&mut r)? {
        match engine.request(&frame) {
            Ok(data) => write_frame(&mut w, &data)?,
            Err(code) => write_frame(
                &mut w,
                serde_json::json!({"error":code}).to_string().as_bytes(),
            )?,
        }
    }
    Ok(())
}
fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(code) => {
            let _ = write_frame(
                &mut io::stdout().lock(),
                serde_json::json!({"error":code}).to_string().as_bytes(),
            );
            ExitCode::from(2)
        }
    }
}
