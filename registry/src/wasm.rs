//! Single-threaded, instance-owned transport. No incoming pointers.
use super::{DATA_LIMIT, Outcome, Registry, SPEC_LIMIT};
use std::cell::RefCell;
const CAP: usize = DATA_LIMIT + SPEC_LIMIT + 128;
#[derive(Default)]
struct Buffers {
    input: Vec<u8>,
    output: Vec<u8>,
    pending: bool,
}
thread_local! { static IO:RefCell<Buffers> = RefCell::default(); }

fn run(data: &[u8]) -> Outcome<Vec<u8>> {
    let frame = std::str::from_utf8(data).map_err(|_| "frame")?;
    let fields: Vec<_> = frame.splitn(5, char::from(0)).collect();
    let [id, on, cut, spec, csv] = fields.as_slice() else {
        return Err("frame");
    };
    let reg = Registry::parse(spec)?;
    if id.is_empty() && on.is_empty() && cut.is_empty() && csv.is_empty() {
        reg.changes()
    } else {
        reg.run(csv, id, on, cut)
    }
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
