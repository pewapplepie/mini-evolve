Write a feed arbiter in Rust. A market-data feed is delivered twice (an A and a B copy)
and the copies arrive interleaved, out of order, and sometimes with a message missing.
The arbiter turns that into one stream in sequence order with no duplicates.

The program must define `pub struct MyFeedArbiter` implementing this trait:

    pub trait FeedArbiter {
        fn new() -> Self;
        /// Called once before any message. Sequences run from 1 to max_sequence. Not timed.
        fn build(&mut self, max_sequence: u64);
        /// A message arrived. Ignore it if its sequence was already seen. Otherwise
        /// write to `out`, in sequence order, every message that is now next in line,
        /// and return how many were written.
        fn on_message(&mut self, msg: &Message, out: &mut [Message]) -> usize;
    }

`Message` is `Copy` with fields `sequence: u64, timestamp: u64, price: i64,
quantity: u32, symbol_id: u16, msg_type: u8, side: u8`. `out` has room for
`max_sequence` messages.

Rules a correct arbiter follows:
- A message is released by the very call that makes it next in line, never later.
- Each sequence is released exactly once, unchanged.
- If a sequence never arrives, everything after it stays held.

Score: millions of messages per second through `on_message` (geometric mean over
several workloads; higher is better). Any wrong output scores 0, and so does a program
that does not compile; the reason is reported in the metrics.

Workloads have 50,000 sequences: a full shuffle with 10% duplicates, and two-feed
streams where each copy is delayed by a few (up to 8) or many (up to 512) positions.

Constraints:
- Safe Rust only, standard library only. `unsafe` is rejected.
- These words are rejected anywhere outside comments: unsafe, extern, fs, env, process,
  io, net, os, ffi, thread, include, macro_rules, asm; so are `#![...]` and `#[path]`.
- Memory allocated in `build` is free; allocation inside `on_message` costs time.

Ideas: index storage by sequence instead of a sorted map; a bitmap or ring buffer for
arrivals; avoid copying a message more than once; keep the common case (message is next
in line, nothing held) on a short path.
