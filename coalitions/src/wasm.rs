//! Single-threaded, instance-owned transport. No incoming pointers.
use super::{MAX_FRAME, Outcome, Request, certify};
use std::cell::RefCell;
const CAP: usize = MAX_FRAME;
#[derive(Default)]
struct Buffers {
    input: Vec<u8>,
    output: Vec<u8>,
    pending: bool,
}
thread_local! { static IO:RefCell<Buffers> = RefCell::default(); }

fn run(data: &[u8]) -> Outcome<Vec<u8>> {
    let req: Request = serde_json::from_slice(data).map_err(|_| "frame")?;
    certify(req.each_ref().map(String::as_str))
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
