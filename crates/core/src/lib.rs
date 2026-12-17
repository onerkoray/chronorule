//! Pure, bounded service-credit profile. No I/O, global state or floating point.
#![no_std]

pub const DIVISOR: i128 = 10_000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    InvalidDivisor,
    NegativeInput,
    Overflow,
}
impl Error {
    pub const fn code(self) -> &'static str {
        match self {
            Self::InvalidDivisor => "invalid_divisor",
            Self::NegativeInput => "negative_input",
            Self::Overflow => "overflow",
        }
    }
}

/// Return the nearest integer, resolving exact halves toward an even integer.
/// Comparing |remainder| with d - |remainder| avoids doubling overflow.
pub fn round_even(n: i128, d: i128) -> Result<i128, Error> {
    if d <= 0 {
        return Err(Error::InvalidDivisor);
    }
    let (q, r) = (n / d, (n % d).abs());
    if r > d - r || (r == d - r && q % 2 != 0) {
        q.checked_add(n.signum()).ok_or(Error::Overflow)
    } else {
        Ok(q)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rate(pub i128);
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Basis(pub i128);

/// A fixed typed graph with two leaves, one product and one rounding operation.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Evaluation {
    pub rate: Rate,
    pub basis: Basis,
    pub product: i128,
    pub result: i128,
}

pub fn evaluate(rate: Rate, basis: Basis) -> Result<Evaluation, Error> {
    if rate.0 < 0 || basis.0 < 0 {
        return Err(Error::NegativeInput);
    }
    let product = rate.0.checked_mul(basis.0).ok_or(Error::Overflow)?;
    Ok(Evaluation {
        rate,
        basis,
        product,
        result: round_even(product, DIVISOR)?,
    })
}

#[derive(Debug, PartialEq, Eq)]
pub struct Terms {
    pub rule: i128,
    pub fact: i128,
    pub interaction: i128,
}

/// Cells ordered by rule index then fact index. Intermediate arithmetic is checked.
pub fn attribute([a, b, c, d]: [i128; 4]) -> Result<Terms, Error> {
    let sub = |x: i128, y: i128| x.checked_sub(y).ok_or(Error::Overflow);
    let rule = sub(c, a)?;
    Ok(Terms {
        rule,
        fact: sub(b, a)?,
        interaction: sub(sub(d, b)?, rule)?,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn half_even() {
        for (n, expected) in [
            (1, 0),
            (3, 2),
            (5, 2),
            (7, 4),
            (-1, 0),
            (-3, -2),
            (-5, -2),
            (-7, -4),
        ] {
            assert_eq!(round_even(n, 2), Ok(expected))
        }
    }
    #[test]
    fn extremes() {
        assert_eq!(round_even(i128::MIN, 1), Ok(i128::MIN));
        assert_eq!(round_even(i128::MAX - 1, i128::MAX), Ok(1));
        assert_eq!(round_even(i128::MIN, i128::MAX), Ok(-1));
        assert_eq!(round_even(i128::MAX / 2, i128::MAX), Ok(0));
    }
    #[test]
    fn invalid_divisors() {
        for d in [0, -1, i128::MIN] {
            assert_eq!(round_even(i128::MIN, d), Err(Error::InvalidDivisor))
        }
    }
    #[test]
    fn fail_closed() {
        assert_eq!(evaluate(Rate(2), Basis(i128::MAX)), Err(Error::Overflow));
        assert_eq!(evaluate(Rate(-1), Basis(100)), Err(Error::NegativeInput));
        assert_eq!(evaluate(Rate(0), Basis(i128::MAX)).unwrap().result, 0);
        assert_eq!(attribute([i128::MIN, 0, 1, 0]), Err(Error::Overflow));
    }
    #[test]
    fn cancellation() {
        assert_eq!(
            attribute([1000, 800, 1250, 1000]),
            Ok(Terms {
                rule: 250,
                fact: -200,
                interaction: -50
            })
        )
    }
    #[test]
    fn small_rational_grid() {
        for d in 1..=50 {
            for n in -1024..=1024 {
                let rounded = round_even(n, d).unwrap();
                let distance = (n - rounded * d).abs() * 2;
                assert!(distance < d || (distance == d && rounded % 2 == 0));
            }
        }
    }
}
/// Two successful endpoint calculations and their counterfactual crosses.
/// An unrepresentable cross is local to that cell. It never erases an endpoint.
#[derive(Debug, PartialEq, Eq)]
pub struct Comparison {
    pub earlier: Evaluation,
    pub later: Evaluation,
    pub old_rule_new_fact: Result<i128, Error>,
    pub new_rule_old_fact: Result<i128, Error>,
    pub delta: i128,
    pub terms: Option<Terms>,
}

pub fn compare(old: (Rate, Basis), new: (Rate, Basis)) -> Result<Comparison, Error> {
    let earlier = evaluate(old.0, old.1)?;
    let later = evaluate(new.0, new.1)?;
    let b = evaluate(old.0, new.1).map(|e| e.result);
    let c = evaluate(new.0, old.1).map(|e| e.result);
    let delta = later
        .result
        .checked_sub(earlier.result)
        .ok_or(Error::Overflow)?;
    let terms = match (b, c) {
        (Ok(u), Ok(v)) => Some(attribute([earlier.result, u, v, later.result])?),
        _ => None,
    };
    Ok(Comparison {
        earlier,
        later,
        old_rule_new_fact: b,
        new_rule_old_fact: c,
        delta,
        terms,
    })
}

#[cfg(test)]
mod comparison_tests {
    use super::*;
    #[test]
    fn crossed_overflow_is_symmetric() {
        for (a, b) in [((2, 0), (1, i128::MAX)), ((1, i128::MAX), (2, 0))] {
            let report = compare((Rate(a.0), Basis(a.1)), (Rate(b.0), Basis(b.1))).unwrap();
            assert!(report.terms.is_none());
            assert_ne!(
                report.old_rule_new_fact.is_err(),
                report.new_rule_old_fact.is_err()
            );
            assert_eq!(report.later.result - report.earlier.result, report.delta);
        }
    }
    #[test]
    fn invalid_endpoint_cannot_be_mistaken_for_missing_attribution() {
        assert_eq!(
            compare((Rate(2), Basis(i128::MAX)), (Rate(0), Basis(0))),
            Err(Error::Overflow)
        );
        assert_eq!(
            compare((Rate(1), Basis(0)), (Rate(-1), Basis(0))),
            Err(Error::NegativeInput)
        );
    }
    #[test]
    fn reversal_and_reconciliation() {
        let values = [0, 1, 2, 3, 5, 4999, 5000, 5001, 9999, 10000, 10001, 17321];
        for r in values {
            for f in values {
                for s in values {
                    for g in values {
                        let (a, b) = ((Rate(r), Basis(f)), (Rate(s), Basis(g)));
                        let x = compare(a, b).unwrap();
                        let y = compare(b, a).unwrap();
                        let (u, v) = (x.terms.unwrap(), y.terms.unwrap());
                        assert_eq!(x.delta, u.rule + u.fact + u.interaction);
                        assert_eq!(x.delta, -y.delta);
                        assert_eq!(u.interaction, v.interaction);
                        assert_eq!(v.rule, -u.rule - u.interaction);
                        assert_eq!(v.fact, -u.fact - u.interaction);
                        if r == s || f == g {
                            assert_eq!(u.interaction, 0)
                        }
                    }
                }
            }
        }
    }
}
