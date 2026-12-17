//! Bounded test adapter for bytes that need not be valid JSON or UTF-8.
#![forbid(unsafe_code)]
use chronorule_coalitions::{Request, verify};
use std::io::{self, BufRead, Read, Write};

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    loop {
        let mut row = Vec::new();
        if input.by_ref().take(2_097_153).read_until(b'\n', &mut row)? == 0 {
            break;
        }
        if row.len() > 2_097_152 || !row.ends_with(b"\n") {
            return Err(io::ErrorKind::InvalidData.into());
        }
        let (request, bytes): (Request, Vec<u8>) = serde_json::from_slice(&row)?;
        writeln!(
            output,
            "{}",
            verify(request.each_ref().map(String::as_str), &bytes).is_ok()
        )?;
    }
    Ok(())
}
