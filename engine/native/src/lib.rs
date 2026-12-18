//! Candidate generation and Jaccard scoring for normalized social posts.
//! Keep the same encounter order as the Python implementation, including ties
//! at the candidate limit. No account identifiers or original URLs are needed.
#[cfg(feature = "extension-module")]
use pyo3::prelude::*;
use std::collections::{HashMap, HashSet};

const BLOCK_LIMIT: usize = 80;
const PAIR_LIMIT: usize = 80_000;
type Post = (String, String);
type Match = (usize, usize, Option<f64>, bool);
type Output = (Vec<Match>, bool);

#[derive(Hash, Eq, PartialEq)]
enum Block<'a> {
    Gram([char; 4]),
    Asset(&'a str),
    Exact(&'a str),
}

pub fn compare(posts: &[Post]) -> Output {
    let mut blocks = HashMap::new();
    let mut lists: Vec<Vec<usize>> = Vec::new();
    let mut tokens = Vec::with_capacity(posts.len());
    for (i, (text, asset)) in posts.iter().enumerate() {
        let mut index = |key| {
            let id = *blocks.entry(key).or_insert_with(|| {
                lists.push(Vec::new());
                lists.len() - 1
            });
            if lists[id].len() <= BLOCK_LIMIT {
                lists[id].push(i);
            }
            id
        };
        let chars: Vec<char> = text.chars().collect();
        let mut grams = Vec::new();
        if chars.len() >= 16 {
            let mut words: Vec<[char; 4]> =
                chars.windows(4).map(|w| [w[0], w[1], w[2], w[3]]).collect();
            words.sort_unstable();
            words.dedup();
            for word in words {
                grams.push(index(Block::Gram(word)));
            }
            grams.sort_unstable();
        }
        if !asset.is_empty() {
            index(Block::Asset(asset));
        }
        if !grams.is_empty() {
            index(Block::Exact(text));
        }
        tokens.push(grams);
    }

    let mut capped = false;
    let mut candidates = HashSet::new();
    // Asset, exact text, then grams. Preserve encounter order within
    // each family so truncation selects exactly the Python reference pairs.
    let mut priority = vec![0u8; lists.len()];
    for (key, id) in blocks {
        let dense = lists[id].len() > BLOCK_LIMIT;
        capped |= dense;
        priority[id] = match key {
            Block::Asset(_) => 0,
            Block::Exact(_) => 1,
            Block::Gram(_) if dense => 3,
            Block::Gram(_) => 2,
        };
    }
    let mut ordered: Vec<_> = lists
        .into_iter()
        .enumerate()
        .filter(|(id, ids)| ids.len() >= 2 && priority[*id] < 3)
        .collect();
    ordered.sort_by_key(|(id, _)| priority[*id]);
    'outer: for (_, ids) in ordered {
        let end = ids.len().min(BLOCK_LIMIT);
        for a in 0..end {
            for b in a + 1..end {
                candidates.insert((ids[a], ids[b]));
                if candidates.len() >= PAIR_LIMIT {
                    capped = true;
                    break 'outer;
                }
            }
        }
    }
    let mut pairs = Vec::new();
    for (i, j) in candidates {
        let asset = !posts[i].1.is_empty() && posts[i].1 == posts[j].1;
        let (a, b) = (&tokens[i], &tokens[j]);
        let (mut left, mut right, mut shared) = (0, 0, 0);
        while left < a.len() && right < b.len() {
            match a[left].cmp(&b[right]) {
                std::cmp::Ordering::Less => left += 1,
                std::cmp::Ordering::Greater => right += 1,
                std::cmp::Ordering::Equal => {
                    shared += 1;
                    left += 1;
                    right += 1;
                }
            }
        }
        let score = shared as f64 / (a.len() + b.len() - shared).max(1) as f64;
        if asset || score >= 0.72 {
            pairs.push((
                i,
                j,
                (!a.is_empty() && !b.is_empty()).then_some(score),
                asset,
            ));
        }
    }
    pairs.sort_unstable_by_key(|p| (p.0, p.1));
    (pairs, capped)
}

#[cfg(feature = "extension-module")]
#[pyfunction]
fn match_posts(py: Python<'_>, posts: Vec<Post>) -> Output {
    py.allow_threads(|| compare(&posts))
}

#[cfg(feature = "extension-module")]
#[pymodule]
fn studio_similarity(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(match_posts, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unicode_and_assets() {
        let post = ("春天在巴黎的街角看见一束金黄色鸢尾花".into(), String::new());
        let short = ("短句".into(), "same".into());
        let rows = [post.clone(), short.clone(), post, short];
        assert_eq!(
            compare(&rows),
            (vec![(0, 2, Some(1.0), false), (1, 3, None, true)], false)
        );
    }

    #[test]
    fn common_grams_are_skipped_but_exact_duplicates_survive() {
        let rows = vec![("a".repeat(18), String::new()); 81];
        let (pairs, capped) = compare(&rows);
        assert!(capped);
        assert_eq!(pairs.len(), 80 * 79 / 2);
    }
}
