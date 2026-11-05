// Feed arbiter: merge two copies of a market-data feed into one in-order stream.
// Everything between the markers may change. MyFeedArbiter must keep that name and keep
// implementing FeedArbiter (see problem.md).

// EVOLVE-BLOCK-START
use crate::types::{FeedArbiter, Message};
use std::collections::BTreeMap;

/// Baseline: hold every message that is not yet next in line in a sorted map.
pub struct MyFeedArbiter {
    next: u64,
    held: BTreeMap<u64, Message>,
}

impl FeedArbiter for MyFeedArbiter {
    fn new() -> Self {
        Self { next: 1, held: BTreeMap::new() }
    }

    fn build(&mut self, _max_sequence: u64) {}

    fn on_message(&mut self, msg: &Message, out: &mut [Message]) -> usize {
        if msg.sequence < self.next {
            return 0; // already released
        }
        self.held.entry(msg.sequence).or_insert(*msg);
        let mut n = 0;
        while let Some(m) = self.held.remove(&self.next) {
            out[n] = m;
            n += 1;
            self.next += 1;
        }
        n
    }
}
// EVOLVE-BLOCK-END
