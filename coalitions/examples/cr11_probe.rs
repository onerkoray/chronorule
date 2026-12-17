//! Test-only transport. Compile the production effect function verbatim.
//! Input lines are arrays of signed decimal strings, in binary mask order.
#![forbid(unsafe_code)]
#[path = "../src/effects.rs"]
mod effects;
use std::io::{self, BufRead, Read, Write};

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    loop {
        let mut line = String::new();
        if input.by_ref().take(16385).read_line(&mut line)? == 0 {
            break;
        }
        if line.len() > 16384 || !line.ends_with('\n') {
            return Err(io::ErrorKind::InvalidData.into());
        }
        let text: Vec<String> = serde_json::from_str(&line)?;
        if !text.len().is_power_of_two() || text.len() > 256 {
            return Err(io::ErrorKind::InvalidData.into());
        }
        let values = text
            .iter()
            .map(|s| s.parse::<i128>().map_err(|_| io::ErrorKind::InvalidData))
            .collect::<Result<Vec<_>, _>>()?;
        let report = effects::analyze(&values, values.len().ilog2() as usize)
            .unwrap_or_else(|code| serde_json::json!({"error":code}));
        writeln!(output, "{report}")?;
    }
    Ok(())
}
