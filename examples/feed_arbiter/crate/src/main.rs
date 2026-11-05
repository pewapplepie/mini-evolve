// Driver for the feed arbiter problem. Fixed: candidates only supply solution.rs.
//
//     worker <result-file>  < workload
//
// Reads the whole workload from stdin before any candidate code runs, replays it
// through a fresh arbiter several times, and writes what the arbiter released and how
// long each pass took to <result-file>. It does not judge the output: evaluate.py does,
// in another process. The one check made here is that every pass released the same
// thing, because only the first pass is written out.
//
// Workload:  u64 max_sequence | u64 passes | messages, 32 bytes each
// Result:    u64 calls | u64 released | u64 passes | u64 passes_agree
//            | passes x u64 nanoseconds | calls x u32 count | released x 32-byte message
// All little-endian.
#![forbid(unsafe_code)]

mod solution;
mod types;

use std::io::{Read, Write};
use std::time::Instant;
use types::{FeedArbiter, Message};

const RECORD: usize = 32;

fn decode(b: &[u8]) -> Message {
    Message {
        sequence: u64::from_le_bytes(b[0..8].try_into().unwrap()),
        timestamp: u64::from_le_bytes(b[8..16].try_into().unwrap()),
        price: i64::from_le_bytes(b[16..24].try_into().unwrap()),
        quantity: u32::from_le_bytes(b[24..28].try_into().unwrap()),
        symbol_id: u16::from_le_bytes(b[28..30].try_into().unwrap()),
        msg_type: b[30],
        side: b[31],
    }
}

fn encode(m: &Message, to: &mut Vec<u8>) {
    to.extend_from_slice(&m.sequence.to_le_bytes());
    to.extend_from_slice(&m.timestamp.to_le_bytes());
    to.extend_from_slice(&m.price.to_le_bytes());
    to.extend_from_slice(&m.quantity.to_le_bytes());
    to.extend_from_slice(&m.symbol_id.to_le_bytes());
    to.push(m.msg_type);
    to.push(m.side);
}

fn main() {
    let result_path = std::env::args().nth(1).expect("usage: worker <result-file>");
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let max_sequence = u64::from_le_bytes(input[0..8].try_into().unwrap());
    let passes = u64::from_le_bytes(input[8..16].try_into().unwrap()) as usize;
    let msgs: Vec<Message> = input[16..].chunks_exact(RECORD).map(decode).collect();
    drop(input);

    // A correct arbiter releases at most max_sequence messages. Keep one more than
    // that, so an arbiter that releases too many is seen to, without unbounded memory.
    let keep = max_sequence as usize + 1;

    // Recording buffers are allocated once, written to so their pages exist, and reused.
    // Allocating them per pass put page faults inside the timed region: a few
    // nanoseconds per message, sometimes, for reasons unrelated to the candidate.
    // The filler is non-zero so the allocator cannot hand back untouched zero pages.
    let filler = Message { sequence: u64::MAX, ..Message::default() };
    let mut counts: Vec<u32> = vec![u32::MAX; msgs.len()];
    let mut released: Vec<Message> = vec![filler; keep];

    let mut nanos: Vec<u64> = Vec::with_capacity(passes);
    let mut first: Option<(Vec<u32>, Vec<Message>)> = None;
    let mut passes_agree = true;

    for _ in 0..passes {
        let mut arbiter = solution::MyFeedArbiter::new();
        arbiter.build(max_sequence);
        // Fresh for every pass, so nothing a previous pass released can be read back.
        let mut out = vec![filler; max_sequence as usize];
        counts.clear();
        released.clear();

        // Recording is inside the timed region on purpose: it is the same small cost
        // for every candidate, and it means every timed pass is also a checked pass.
        let start = Instant::now();
        for msg in &msgs {
            let n = arbiter.on_message(msg, &mut out);
            counts.push(n.min(u32::MAX as usize) as u32);
            let take = n.min(out.len()).min(keep - released.len());
            released.extend_from_slice(&out[..take]);
        }
        nanos.push(start.elapsed().as_nanos() as u64);

        match &first {
            None => first = Some((counts.clone(), released.clone())),
            Some((c, r)) => passes_agree &= *c == counts && *r == released,
        }
    }

    let (counts, released) = first.unwrap_or_default();
    let mut result = Vec::with_capacity(32 + 8 * passes + 4 * counts.len() + RECORD * released.len());
    for header in [counts.len() as u64, released.len() as u64, passes as u64, passes_agree as u64] {
        result.extend_from_slice(&header.to_le_bytes());
    }
    for ns in &nanos {
        result.extend_from_slice(&ns.to_le_bytes());
    }
    for count in &counts {
        result.extend_from_slice(&count.to_le_bytes());
    }
    for message in &released {
        encode(message, &mut result);
    }
    std::fs::File::create(result_path).unwrap().write_all(&result).unwrap();
}
