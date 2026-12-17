//! In-process immutable policy handle. A handle can serve concurrent callers.
#![deny(unsafe_code)]
use chronorule_registry::{CLAIM_LIMIT, Prepared};
pub use chronorule_registry::{DATA_LIMIT, Outcome, SPEC_LIMIT};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

#[cfg(target_arch = "wasm32")]
#[allow(unsafe_code)]
mod wasm;
pub const MAX_ROWS: usize = 256;
pub const MAX_REQUEST: usize = 4 * 1024 * 1024;
pub const MAX_RESPONSE: usize = 16 * 1024 * 1024;
#[derive(Clone, Copy, Debug)]
pub struct Query<'a> {
    pub csv: &'a str,
    pub id: &'a str,
    pub on: &'a str,
    pub cut: &'a str,
}
pub struct Engine<'a> {
    plan: Prepared<'a>,
    digest: String,
}
impl<'a> Engine<'a> {
    pub fn compile(spec: &'a str) -> Outcome<Self> {
        Ok(Self {
            plan: Prepared::compile(spec)?,
            digest: format!("{:x}", Sha256::digest(spec.as_bytes())),
        })
    }
    /// Full artifact identity for local cache selection only. Never add to a historical receipt.
    pub fn digest(&self) -> &str {
        &self.digest
    }
    pub fn run(&self, q: Query<'_>) -> Outcome<Vec<u8>> {
        self.plan.run(q.csv, q.id, q.on, q.cut)
    }
    pub fn changes(&self) -> Outcome<Vec<u8>> {
        self.plan.changes()
    }
    pub fn verify(&self, q: Query<'_>, claim: &[u8]) -> Outcome<()> {
        if claim.len() > CLAIM_LIMIT {
            return Err("too_large");
        }
        if self.run(q)? != claim {
            return Err("receipt_mismatch");
        }
        Ok(())
    }
    /// Return a slot for every query. Envelope limits abort the entire batch.
    pub fn batch(&self, queries: &[Query<'_>]) -> Outcome<Vec<Outcome<Vec<u8>>>> {
        if queries.len() > MAX_ROWS {
            return Err("batch_limit");
        }
        let mut used = 0;
        for q in queries {
            for s in [q.id, q.on, q.cut, q.csv] {
                if s.len() > MAX_REQUEST - used {
                    return Err("request_limit");
                }
                used += s.len();
            }
        }
        let mut out = Vec::with_capacity(queries.len());
        let mut total = 0;
        for &q in queries {
            let result = self.run(q);
            if let Ok(bytes) = &result {
                total += bytes.len();
                if total > MAX_RESPONSE {
                    return Err("response_limit");
                }
            }
            out.push(result);
        }
        Ok(out)
    }
    pub fn info(&self) -> Value {
        json!({"protocol":"cr-batch/1","sha256":self.digest,"editions":self.plan.editions(),"boundaries":self.plan.boundaries()})
    }
    /// One JSON request. Success and per-row errors are encoded independently.
    pub fn request(&self, raw: &[u8]) -> Outcome<Vec<u8>> {
        if raw.len() > MAX_REQUEST {
            return Err("request_limit");
        }
        let text = std::str::from_utf8(raw).map_err(|_| "request_format")?;
        if text == r#""changes""# {
            return self.changes();
        }
        // Each wire tuple is [csv, decision, effective day, knowledge cut].
        let rows: Vec<[String; 4]> = serde_json::from_str(text).map_err(|_| "request_format")?;
        let qs = rows
            .iter()
            .map(|[csv, id, on, cut]| Query { csv, id, on, cut })
            .collect::<Vec<_>>();
        let mut reply = vec![b'['];
        for (i, result) in self.batch(&qs)?.into_iter().enumerate() {
            if i > 0 {
                reply.push(b',')
            }
            let item = match result {
                Ok(data) => ("ok", String::from_utf8(data).map_err(|_| "internal")?),
                Err(code) => ("error", code.to_string()),
            };
            serde_json::to_writer(&mut reply, &item).map_err(|_| "internal")?;
            if reply.len() >= MAX_RESPONSE {
                return Err("response_limit");
            }
        }
        reply.push(b']');
        Ok(reply)
    }
}
