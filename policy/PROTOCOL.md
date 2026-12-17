# CR12 · Standardized rate replay protocol 1

## Question and sampling

Can an evaluator distinguish a change to an effective schedule from a change to what was announced for the same day? Test both date axes with narrow, source-linked histories. Select public national VAT or GST rate changes for which a dated announcement or notice and a second official record permit cross-checking. Include staggered, temporary, restored and withdrawn schedules. Exclude transitional supplies, exemptions, goods classification, credits and subnational surcharges. Select Germany's reduced rate as a second class for the same dates. Use Ecuador's general treatment outside Manabí and Esmeraldas. Treat Canadian GST as federal only.

This is a purposive stress test. The historical unit is a country, rate class and boundary day. The two German classes share policy events. There are 12 implemented rate changes on 10 distinct country-days and one withdrawn plan. Countries, repeated probes, sources and classes are not independent statistical observations. Do not estimate world prevalence, household effects or tax liability.

## Time

Each local registry covers just the day before a boundary, the boundary itself and the next day, with an exclusive end. At a cut before the first admission there is no edition. Outside its effective window there is no rule. Dates are local civil days at day resolution. Admission is a documented information anchor, sometimes reconstructed from a later official statement. It is not a system timestamp, enactment date or claim of earliest public availability. Later corroboration is external to the engine and never supplies a future revision at an earlier cut.

* For each implemented transition compare the day before to the boundary at a fixed admission. The result is a projection from that vintage, checked against the historical schedule.
* For South Africa 2025 run the proposed boundary, the same boundary after withdrawal, and two fixed-day comparisons across the knowledge change, one on the target date and one on the preceding day. Count neither the projected increase nor its withdrawal as implemented changes. Use the dated government statement on April 24. Record the alternate April 23 reference and separately quantify its one-day sensitivity.
* Probe each boundary at −1, 0 and +1 days for each included cut and around the second admission. Require explicit errors before admission and outside the effective window. Replaying the original cut with a later edition appended must leave the complete certificate unchanged.

## Measurement

For each comparison use 10,000 abstract net units and multiply by the rate in basis points, dividing by 10,000 once with ties to even. One output unit at this base equals one basis point. Primary outcomes are the signed rate difference and the difference between endpoints. Report no currency or invoice figures. In a separate scenario, raise the net base to 12,000 only at B to isolate the rule, base and interaction terms. Use this stress scenario only when the endpoints differ in time. All bases and rounding conventions are synthetic.

Independently test every positive base from 1 through P, with P twice the least common multiple of the reduced rate denominators. Adding P to the base translates both unrounded outputs by even integers. This preserves rounding residuals including ties. Thus every possible rounding error pattern is represented. Equality of the rounded endpoints need not be periodic. Count ties between rounded outputs only on this finite grid. Report the maximal absolute deviation of the rounded difference from the exact rational difference.

## Validation and exclusions

Compare each certificate to the independent CR2 interpreter, then check every mask against a direct fractional calculation from manually recorded percentage landmarks. Generate the streams deterministically and require byte equality across the native Rust CLI, shipped Wasm in Node and Python for positive and negative probes. Recheck the browser exports. No inferred dates, imputation, exclusion of failed comparisons, tuning to performance or network calls in replication. Manual extraction and the second record check are by one project workflow. No independent human transcription audit or cryptographic authentication of upstream documents is claimed.
