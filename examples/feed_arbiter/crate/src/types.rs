// Types for the feed arbiter problem. Fixed: candidates cannot change this file.

/// One market-data message. The two feeds carry identical copies of each message.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Message {
    pub sequence: u64,
    pub timestamp: u64,
    pub price: i64,
    pub quantity: u32,
    pub symbol_id: u16,
    pub msg_type: u8,
    pub side: u8,
}

pub trait FeedArbiter {
    fn new() -> Self;

    /// Called once, before any message. Sequences run from 1 to `max_sequence`.
    /// Not timed.
    fn build(&mut self, max_sequence: u64);

    /// A message arrived from either feed. Ignore it if its sequence was already
    /// seen. Otherwise write to `out`, in sequence order, every message that is now
    /// next in line, and return how many were written. A message is next in line once
    /// every earlier sequence has been released, and must be released by the call
    /// that makes it so, not later.
    fn on_message(&mut self, msg: &Message, out: &mut [Message]) -> usize;
}
