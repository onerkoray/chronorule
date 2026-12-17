//! Only the CLI touches files. Diagnostics are stable short error codes on stderr.
use chronorule_asof::{MAX_BYTES, Outcome, day, replay};
use chronorule_receipt::{
    MAX_HISTORY, MAX_RECEIPT, diff, encode, history, receipt, verify, verify_diff, verify_history,
};
use std::{
    env,
    fs::File,
    io::{self, Read, Write},
    process::ExitCode,
};
const USAGE: &str = "ChronoRule 0.1.0-alpha.3
chronorule replay LEDGER DECISION ON CUT [OUTPUT]
chronorule view LEDGER DECISION ON CUT [OUTPUT]
chronorule diff LEDGER DECISION ON EARLIER LATER [OUTPUT]
chronorule verify LEDGER DECISION ON CUT RECEIPT
chronorule verify-diff LEDGER DECISION ON EARLIER LATER DIFF
chronorule history LEDGER DECISION ON START THROUGH [OUTPUT]
chronorule verify-history LEDGER DECISION ON START THROUGH HISTORY
Dates use YYYY-MM-DD. Optional output paths must be new files.";
fn read(path: &str, max: usize) -> Outcome<Vec<u8>> {
    let mut bytes = Vec::new();
    File::open(path)
        .map_err(|_| "input_io")?
        .take((max + 1) as u64)
        .read_to_end(&mut bytes)
        .map_err(|_| "input_io")?;
    if bytes.len() > max {
        return Err("too_large");
    }
    Ok(bytes)
}
fn run(args: &[String]) -> Outcome<()> {
    if args.len() == 1 && matches!(args[0].as_str(), "--help" | "-h") {
        println!("{USAGE}");
        return Ok(());
    }
    let [op, file, id, on, cut, tail @ ..] = args else {
        return Err("usage");
    };
    let base = match op.as_str() {
        "history" | "diff" | "verify" => 1,
        "verify-history" | "verify-diff" => 2,
        "replay" | "view" => 0,
        _ => return Err("usage"),
    };
    if tail.len() < base || tail.len() > base + usize::from(!op.starts_with("verify")) {
        return Err("usage");
    }
    if !chronorule_asof::token(id) {
        return Err("invalid_token");
    }
    let input = String::from_utf8(read(file, MAX_BYTES)?).map_err(|_| "row_format")?;
    let on = day(on)?;
    let start = day(cut)?;
    let initial = || replay(&input, on, start);
    let data = match op.as_str() {
        "history" => encode(&history(id, &input, on, start, day(&tail[0])?)?),
        "verify-history" => {
            verify_history(
                id,
                &input,
                on,
                start,
                day(&tail[0])?,
                &read(&tail[1], MAX_HISTORY)?,
            )?;
            b"VERIFIED\n".to_vec()
        }
        "replay" => encode(&receipt(id, &initial()?)?),
        "view" => initial()?.prefix().as_bytes().to_vec(),
        "verify-diff" => {
            verify_diff(
                id,
                &initial()?,
                &replay(&input, on, day(&tail[0])?)?,
                &read(&tail[1], MAX_RECEIPT)?,
            )?;
            b"VERIFIED\n".to_vec()
        }
        "verify" => {
            verify(id, &initial()?, &read(&tail[0], MAX_RECEIPT)?)?;
            b"VERIFIED\n".to_vec()
        }
        "diff" => encode(&diff(
            id,
            &initial()?,
            &replay(&input, on, day(&tail[0])?)?,
        )?),
        _ => return Err("usage"),
    };
    if let Some(path) = tail.get(base) {
        File::create_new(path)
            .and_then(|mut f| f.write_all(&data))
            .map_err(|_| "output_io")
    } else {
        io::stdout()
            .lock()
            .write_all(&data)
            .map_err(|_| "output_io")
    }
}
fn main() -> ExitCode {
    let args = env::args_os()
        .skip(1)
        .map(|a| a.into_string().map_err(|_| "argument_encoding"))
        .collect::<Outcome<Vec<_>>>();
    match args.and_then(|a| run(&a)) {
        Ok(()) => ExitCode::SUCCESS,
        Err(code) => {
            if code == "usage" {
                eprintln!("{USAGE}")
            }
            eprintln!("ERROR {code}");
            ExitCode::from(2)
        }
    }
}
