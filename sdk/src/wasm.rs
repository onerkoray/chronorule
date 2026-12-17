//! Single-threaded, instance-owned transport. No incoming pointers.
use super::{Engine, MAX_REQUEST, Outcome, SPEC_LIMIT};
use std::cell::RefCell;
use std::sync::OnceLock;
const CAP: usize = MAX_REQUEST;
#[derive(Default)]
struct Buffers {
    input: Vec<u8>,
    output: Vec<u8>,
    pending: bool,
}
thread_local! { static IO:RefCell<Buffers> = RefCell::default(); }

// A single initialized handle per WebAssembly instance. The owning runtime
// releases the policy storage together with that instance.
static SOURCE: OnceLock<String> = OnceLock::new();
static POLICY: OnceLock<Engine<'static>> = OnceLock::new();
fn run(data: &[u8]) -> Outcome<Vec<u8>> {
    if let Some(engine) = POLICY.get() {
        return engine.request(data);
    }
    if data.len() > SPEC_LIMIT {
        return Err("too_large");
    }
    let text = std::str::from_utf8(data).map_err(|_| "syntax")?;
    SOURCE.set(text.to_owned()).map_err(|_| "invalid_handle")?;
    let engine = Engine::compile(SOURCE.get().ok_or("internal")?)?;
    let info = engine.info().to_string().into_bytes();
    POLICY.set(engine).map_err(|_| "invalid_handle")?;
    Ok(info)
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
