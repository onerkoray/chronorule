-- Derive all knowledge boundaries, including those of other effective days.
-- Reduce to a change log only after performing the two temporal joins.
WITH boundaries(t) AS (
    SELECT :start
    UNION SELECT kf FROM versions WHERE kf BETWEEN :start AND :end
    UNION SELECT ku FROM versions WHERE ku BETWEEN :start AND :end
), joined AS (
    SELECT t, r.id rate, b.id basis, r.amount rate_value, b.amount basis_value
    FROM boundaries
    LEFT JOIN versions r ON r.kind='rate'
      AND r.vf <= :day AND (r.vu='' OR :day<r.vu)
      AND r.kf <= t AND (r.ku='' OR t<r.ku)
    LEFT JOIN versions b ON b.kind='basis'
      AND b.vf <= :day AND (b.vu='' OR :day<b.vu)
      AND b.kf <= t AND (b.ku='' OR t<b.ku)
), transitions AS (
    SELECT *, lag(rate) OVER (ORDER BY t) old_rate,
              lag(basis) OVER (ORDER BY t) old_basis
    FROM joined
)
SELECT t, rate, basis, rate_value, basis_value
FROM transitions
WHERE t=:start OR rate IS NOT old_rate OR basis IS NOT old_basis
ORDER BY t;
