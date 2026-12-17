#![forbid(unsafe_code)]
use chronorule_coalitions::{MAX_FRAME, Request, certify};
use std::io::{self, BufRead, Read, Write};

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut out = io::stdout().lock();
    let mut buf = Vec::new();
    loop {
        buf.clear();
        let n = input
            .by_ref()
            .take(MAX_FRAME as u64 + 1)
            .read_until(b'\n', &mut buf)?;
        if n == 0 {
            return Ok(());
        }
        if n > MAX_FRAME || buf.last() != Some(&b'\n') {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "oversize or unterminated frame",
            ));
        }
        let result = serde_json::from_slice::<Request>(&buf)
            .map_err(|_| "frame")
            .and_then(|x| certify(x.each_ref().map(String::as_str)));
        match result {
            Ok(bytes) => out.write_all(&bytes)?,
            Err(code) => writeln!(out, "{}", serde_json::json!({"error":code}))?,
        }
        out.flush()?;
    }
}
