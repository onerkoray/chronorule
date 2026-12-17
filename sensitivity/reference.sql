-- Independent closed-form check. Build four inclusive income cells directly from thresholds.
WITH bands(y,band,lo,hi) AS (
  SELECT y,'L',0,a FROM cuts UNION ALL
  SELECT y,'LM',a+1,b FROM cuts UNION ALL
  SELECT y,'UM',b+1,c FROM cuts UNION ALL
  SELECT y,'H',c+1,200000 FROM cuts
), lookup AS (
  SELECT p.*, b.band, b.lo, b.hi, t.lo AS tl, t.hi AS th
  FROM panel p LEFT JOIN bands b ON p.y=b.y AND p.x BETWEEN b.lo AND b.hi
  LEFT JOIN bands t ON p.y=t.y AND p.recorded=t.band
)
SELECT code,y,band,lo,hi,
 CASE WHEN lo=0 THEN hi+1-x WHEN hi=200000 THEN x-lo+1
      ELSE min(x-lo+1,hi-x+1) END AS distance,
 CASE WHEN x IS NOT NULL AND tl IS NOT NULL THEN max(tl,min(x,th))-x END AS edit
FROM lookup ORDER BY code,y;

