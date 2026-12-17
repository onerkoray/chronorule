//! Single-threaded browser adapter. Only the Rust owner allocates the buffers.
//! The host writes the input between reserve and invoke. Copy the output before
//! any subsequent call. No borrowed pointer or length is accepted from the host.
use chronorule_asof::{MAX_BYTES, Outcome, day, replay, token};
use chronorule_receipt::{
    MAX_HISTORY, diff, encode, history, receipt, verify, verify_diff, verify_history,
};
use std::cell::RefCell;

const CAP: usize = MAX_BYTES + MAX_HISTORY + 256;
#[derive(Default)]
struct Buffers {
    input: Vec<u8>,
    output: Vec<u8>,
    pending: bool,
}
thread_local! { static IO:RefCell<Buffers> = RefCell::default(); }

/// Format is six LF-delimited ASCII fields followed by a ledger and opaque
/// claim bytes. The final field is the decimal byte count of the ledger.
fn run(data: &[u8]) -> Outcome<Vec<u8>> {
    let mut chunks = data.splitn(6, |b| *b == b'\n');
    let [op, id, on, from, to, body] = std::array::from_fn(|_| chunks.next().unwrap_or_default());
    let ascii = |s| std::str::from_utf8(s).map_err(|_| "row_format");
    let id = ascii(id)?;
    if !token(id) {
        return Err("invalid_token");
    }
    let (on, from) = (day(ascii(on)?)?, day(ascii(from)?)?);
    let end = || day(ascii(to)?);
    let pos = body
        .iter()
        .take(8)
        .position(|b| *b == b'\n')
        .ok_or("frame")?;
    let len = ascii(&body[..pos])?.parse::<usize>().map_err(|_| "frame")?;
    if len > MAX_BYTES {
        return Err("too_large");
    }
    let (raw, claim) = body[pos + 1..].split_at_checked(len).ok_or("frame")?;
    let input = ascii(raw)?;
    let first = || replay(input, on, from);
    let last = || replay(input, on, end()?);
    if !op.starts_with(b"verify") && !claim.is_empty() {
        return Err("frame");
    }
    match op {
        b"history" => return Ok(encode(&history(id, input, on, from, end()?)?)),
        b"diff" => return Ok(encode(&diff(id, &first()?, &last()?)?)),
        b"view" => return Ok(first()?.prefix().as_bytes().to_vec()),
        b"replay" => return Ok(encode(&receipt(id, &first()?)?)),
        b"verify" => verify(id, &first()?, claim)?,
        b"verify-diff" => verify_diff(id, &first()?, &last()?, claim)?,
        b"verify-history" => verify_history(id, input, on, from, end()?, claim)?,
        _ => return Err("usage"),
    }
    Ok(b"VERIFIED\n".to_vec())
}

// SAFETY: The four CR-prefixed symbols have unique names in this standalone module.
#[unsafe(no_mangle)]
pub extern "C" fn cr_reserve(n: usize) -> *mut u8 {
    IO.with_borrow_mut(|b| {
        b.pending = false;
        b.output.clear();
        if n == 0 || n > CAP {
            return std::ptr::null_mut();
        }
        b.input.resize(n, 0);
        b.pending = true;
        b.input.as_mut_ptr()
    })
}
#[unsafe(no_mangle)]
pub extern "C" fn cr_invoke() -> i32 {
    IO.with_borrow_mut(|b| {
        let result = if std::mem::take(&mut b.pending) {
            run(&b.input)
        } else {
            Err("frame")
        };
        b.input.fill(0);
        match result {
            Ok(bytes) => {
                b.output = bytes;
                0
            }
            Err(code) => {
                b.output = code.as_bytes().to_vec();
                2
            }
        }
    })
}
#[unsafe(no_mangle)]
pub extern "C" fn cr_output() -> *const u8 {
    IO.with_borrow(|b| b.output.as_ptr())
}
#[unsafe(no_mangle)]
pub extern "C" fn cr_length() -> usize {
    IO.with_borrow(|b| b.output.len())
}
