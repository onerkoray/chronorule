//! Local test transport for the registry receipt projection checked by CR14.
#![forbid(unsafe_code)]
use chronorule_registry::Registry;
use std::io::{self, BufRead, Read, Write};

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    loop {
        let mut buf = Vec::new();
        if input.by_ref().take(1048577).read_until(b'\n', &mut buf)? == 0 {
            break;
        }
        if buf.len() > 1048576 || !buf.ends_with(b"\n") {
            return Err(io::ErrorKind::InvalidData.into());
        }
        let [program, csv, on, cut]: [String; 4] = serde_json::from_slice(&buf)?;
        match Registry::parse(&program).and_then(|reg| reg.run(&csv, "test", &on, &cut)) {
            Ok(receipt) => output.write_all(&receipt)?,
            Err(code) => writeln!(output, "{}", serde_json::json!({"error":code}))?,
        }
    }
    Ok(())
}
