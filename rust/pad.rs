use std::io::{self, Read};
use std::thread;

type Pad = (i64, i64, i64);

fn first_hit(pads: &[Pad], gap: i64, workers: usize) -> Option<(usize, usize)> {
    // Stride across triangular rows to distribute the long and short rows evenly.
    let scan = |start| {
        for i in (start..pads.len()).step_by(workers) {
            let (x, y, r) = pads[i];
            for (j, &(a, b, s)) in pads[..i].iter().enumerate() {
                let limit = gap + r + s;
                if (x - a).abs() <= limit && (x - a).pow(2) + (y - b).pow(2) <= limit.pow(2) {
                    return Some((i, j));
                }
            }
        }
        None
    };
    if workers == 1 {
        return scan(1);
    }
    thread::scope(|scope| {
        let jobs: Vec<_> = (1..=workers)
            .map(|i| scope.spawn(move || scan(i)))
            .collect();
        jobs.into_iter().filter_map(|job| job.join().unwrap()).min()
    })
}

fn main() -> Result<(), &'static str> {
    let mut input = String::new();
    io::stdin()
        .take(262145)
        .read_to_string(&mut input)
        .map_err(|_| "input")?;
    if input.len() > 262144 {
        return Err("oversize");
    }
    let mut tokens = input.split_ascii_whitespace();
    if tokens.next() != Some("SBPAD1") {
        return Err("protocol");
    }
    let token = tokens.next().ok_or("token")?;
    if token.len() != 64 || !token.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("token");
    }
    let mut number = |lo: i64, hi: i64| {
        tokens
            .next()
            .and_then(|s| s.parse::<i64>().ok())
            .filter(|n| (lo..=hi).contains(n))
            .ok_or("invalid integer")
    };
    let requested = number(1, 64)? as usize;
    let gap = number(1, 20_000_000)?;
    let count = number(1, 6144)? as usize;
    let mut pads = Vec::with_capacity(count);
    for _ in 0..count {
        // Half-micron bounds keep squared distances and their sum within i64.
        pads.push((
            number(-40_000_000, 40_000_000)?,
            number(-40_000_000, 40_000_000)?,
            number(1, 10_000_000)?,
        ));
    }
    if tokens.next().is_some() {
        return Err("trailing input");
    }
    let cpus = thread::available_parallelism().map_or(1, usize::from);
    let workers = requested.min(count).min(cpus.saturating_sub(1).max(1));
    match first_hit(&pads, gap, workers) {
        Some((i, j)) => println!("SBPAD1 {token} HIT {i} {j}"),
        None => println!("SBPAD1 {token} CLEAR"),
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn earliest_pair_even_when_a_later_row_finishes_first() {
        for n in [1, 2, 4, 8] {
            let pads = [(0, 0, 3), (12, 0, 3), (6, 0, 1), (12, 0, 3)];
            assert_eq!(first_hit(&pads, 2, n), Some((2, 0)));
            assert_eq!(first_hit(&pads[..3], 1, n), None);
        }
    }

    #[test]
    fn extreme_coordinates() {
        let pads = [
            (-40_000_000, -40_000_000, 10_000_000),
            (40_000_000, 40_000_000, 10_000_000),
        ];
        assert_eq!(first_hit(&pads, 20_000_000, 2), None);
    }
}
