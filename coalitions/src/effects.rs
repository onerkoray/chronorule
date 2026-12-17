use chronorule_registry::Outcome;
use serde_json::{Value, json};

fn gcd(mut a: u128, mut b: u128) -> u128 {
    while b != 0 {
        (a, b) = (b, a % b)
    }
    a
}
// All proper subsets matter, because changing an additional factor can restore baseline.
fn minimal(values: &[i128], good: impl Fn(i128) -> bool) -> Vec<usize> {
    let mut result = Vec::new();
    for (mask, &value) in values.iter().enumerate() {
        if good(value) && !result.iter().any(|&s| mask & s == s) {
            result.push(mask)
        }
    }
    result
}
pub(super) fn analyze(v: &[i128], n: usize) -> Outcome<Value> {
    let last = v[v.len() - 1];
    let delta = last.checked_sub(v[0]).ok_or("effect_overflow")?;
    let mut d = v.to_vec();
    for bit in 0..n {
        for mask in 0..d.len() {
            if mask & (1 << bit) != 0 {
                d[mask] = d[mask]
                    .checked_sub(d[mask ^ (1 << bit)])
                    .ok_or("effect_overflow")?;
            }
        }
    }
    // For up to 8 players the common denominator divides lcm(1,...,8) = 840.
    let denom = (1..=n as i128).fold(1i128, |l, k| l * k / gcd(l as u128, k as u128) as i128);
    let mut shares = vec![0i128; n];
    for (mask, &value) in d.iter().enumerate().skip(1) {
        let part = value
            .checked_mul(denom / i128::from(mask.count_ones()))
            .ok_or("effect_overflow")?;
        for (i, num) in shares.iter_mut().enumerate() {
            if mask & (1 << i) != 0 {
                *num = num.checked_add(part).ok_or("effect_overflow")?;
            }
        }
    }
    let sum = shares
        .iter()
        .try_fold(0i128, |a, &b| a.checked_add(b))
        .ok_or("effect_overflow")?;
    if Some(sum) != delta.checked_mul(denom) {
        return Err("effect_overflow");
    }
    let fractions = shares
        .into_iter()
        .map(|a| {
            let k = gcd(a.unsigned_abs(), denom as u128) as i128;
            [(a / k).to_string(), (denom / k).to_string()]
        })
        .collect::<Vec<_>>();
    Ok(
        json!({"delta":delta.to_string(),"dividends":d.iter().map(i128::to_string).collect::<Vec<_>>(),
        "shapley":fractions,"minimal_change":minimal(v,|x|x!=v[0]),"minimal_target":minimal(v,|x|x==last)}),
    )
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn offset_and_nonmonotone() {
        let v = [0, 1, 0, 0, 0, 0, 0, 1];
        let e = analyze(&v, 3).unwrap();
        assert_eq!(e["minimal_target"], json!([1]));
        assert_eq!(e["shapley"], json!([["2", "3"], ["1", "6"], ["1", "6"]]));
        let same = analyze(&[5, 7, 3, 5], 2).unwrap();
        assert_eq!(same["minimal_target"], json!([0]));
        assert_eq!(same["minimal_change"], json!([1, 2]));
    }
    #[test]
    fn checked() {
        assert_eq!(analyze(&[i128::MIN, i128::MAX], 1), Err("effect_overflow"));
        assert_eq!(analyze(&[0, i128::MAX, 0, 0], 2), Err("effect_overflow"));
        assert_eq!(
            analyze(&[0, i128::MIN], 1).unwrap()["shapley"][0][0],
            i128::MIN.to_string()
        );
    }
}
