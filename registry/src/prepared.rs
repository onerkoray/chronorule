//! A finite, immutable index over validated policy editions.
//! Indexes contain positions and borrowed policy tokens only, never facts or receipts.
use super::{Map, Outcome, Registry, Rule, Set, day, token};

struct Slice<'a> {
    start: &'a str,
    order: Vec<usize>,
    external: Set<&'a str>,
}
pub struct Prepared<'a> {
    registry: Registry<'a>,
    slices: Vec<Vec<Slice<'a>>>,
}
impl<'a> Prepared<'a> {
    /// Compile once per immutable source. Each interval starts at an effective boundary.
    pub fn compile(source: &'a str) -> Outcome<Self> {
        let registry = Registry::parse(source)?;
        let mut slices = Vec::with_capacity(registry.editions.len());
        for ed in &registry.editions {
            let by_start: Map<_, _> = ed
                .rules
                .iter()
                .enumerate()
                .map(|(i, r)| ((r.key, r.start), i))
                .collect();
            let mut timeline = Vec::new();
            for start in ed.points() {
                let mut order = Vec::new();
                let mut external = Set::new();
                for rule in ed.graph(start, registry.root)? {
                    order.push(by_start[&(rule.key, rule.start)]);
                    external.extend(
                        rule.inputs
                            .keys()
                            .filter(|name| !rule.links.contains_key(*name))
                            .copied(),
                    );
                }
                // Empty slices are explicit tombstones. Never fall back across a gap.
                timeline.push(Slice {
                    start,
                    order,
                    external,
                });
            }
            slices.push(timeline);
        }
        Ok(Self { registry, slices })
    }
    pub fn editions(&self) -> usize {
        self.slices.len()
    }
    pub fn boundaries(&self) -> usize {
        self.slices.iter().map(Vec::len).sum()
    }
    pub fn changes(&self) -> Outcome<Vec<u8>> {
        self.registry.changes()
    }
    pub fn run(&self, csv: &str, id: &str, on: &str, cut: &str) -> Outcome<Vec<u8>> {
        day(on)?;
        day(cut)?;
        token(id)?;
        let index = self
            .registry
            .editions
            .partition_point(|ed| ed.admitted <= cut)
            .checked_sub(1)
            .ok_or("no_edition")?;
        let ed = &self.registry.editions[index];
        let timeline = &self.slices[index];
        let position = timeline
            .partition_point(|s| s.start <= on)
            .checked_sub(1)
            .ok_or("no_rule")?;
        let slice = &timeline[position];
        if slice.order.is_empty() {
            return Err("no_rule");
        }
        let order = slice.order.iter().map(|&i| -> &Rule<'a> { &ed.rules[i] });
        self.registry
            .execute(ed, order, &slice.external, (csv, id, on, cut))
    }
}
