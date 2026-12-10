# TRAILBLAZER-ALZ 2 donanemab: posted-results audit of iADRS/CDR-SB benefit vs ARIA-E/ARIA-H harm (NNT vs NNH)

We audited the official ClinicalTrials.gov results from TRAILBLAZER-ALZ 2, a 76-week trial of the Alzheimer's antibody drug donanemab in 1,736 patients with early disease, verifying every quoted figure and passing 34 of 34 arithmetic checks. Donanemab cleared amyloid plaques and slowed cognitive and functional decline by 22% to 29% relative to placebo, yet it did not slow tau protein buildup on brain scans (p = 0.45) and was linked to extra whole-brain volume loss. On safety, brain swelling (ARIA-E) was reported in 23.4% of treated patients versus 1.9% on placebo (roughly 1 in 5 extra patients treated), and microbleeds occurred in 19.5% versus 7.4%. Most swelling was non-serious, whereas serious brain swelling happened in 1.5% of treated patients (about 1 in 66) versus 0% on placebo—far rarer than treatment benefit.

## Technical claim

**Claim (supported).** In the ClinicalTrials.gov posted results for TRAILBLAZER-ALZ 2
(NCT04437511, donanemab vs placebo, 76 weeks), the efficacy and harm numbers below appear
verbatim in the pinned record, and the record is internally consistent (34/34 arithmetic checks).
Investigator-reported ARIA-E has NNH 4.65 (95% CI 4.07–5.39). A distribution-based CDR-SB "win"
has NNT 6.53 (4.84–10.13), so the point estimate is LHH = 0.71. Combining the CI endpoints gives
a crude range of 0.40–1.11, which **spans 1**, so this record does **not** establish that ARIA-E is
more frequent than benefit. Against responder-style threshold NNTs (9.2–11.1), LHH is 0.42–0.50.
Serious ARIA-E (NNH 65.6) is clearly rarer than that benefit: LHH 10.0, crude range 3.8–27.3.

## Source (data kernel)

| Field | Value |
|---|---|
| Target | `uri:ctgov:NCT04437511` |
| Pinned input | `corpus` / `NCT04437511`, sha256 `15f66049283cda0dc5aa18e0258645f50c87a983364536470e39a03f79b15978` (26,570 bytes) |
| Fetch receipt | `f1a6c0ce49e543d69eecf9b04abad45fbef1fc151d6dc7a867a8e1f8fa9f8459` (node-bound), first MCP pin `65549331ef9857ba75695c22610cb628ebd43707ddc3b2e0dd23c50253b62a67` |
| Upstream | ClinicalTrials.gov v2 (`fetchedVia: clinicaltrials_v2`, record sha256 `a1d29378…5b4f`), results first posted 2024-05-20, public domain |

The record is Westmarch's structured re-rendering of the ClinicalTrials.gov study JSON.
"Verbatim" here means verbatim to this pinned corpus record. The audit did not re-parse the raw registry JSON.

## Method (compute kernel)

`audit.py` (Python 3.12 stdlib only; `python3 -I /work/audit.py`, offline) does four things:

1. It reads `/inputs/manifest.json`, re-hashes the pinned bytes against the lock and checks the record ID.
2. It extracts every number with an anchored regex on a named paragraph and requires exactly one match.
   Each matched line becomes a verbatim quote with its paragraph ID and SHA-256 (41 quotes).
3. It runs 34 internal-consistency checks: arm totals, completers plus dropouts, the dropout
   reasons, percentages against counts, AE denominators against the safety population, arm LS-mean
   differences against the posted difference, and 95% CI against diff ± 1.96·SE. The checks allow
   for the rounding of each posted decimal.
4. It compares 8 claimed value groups (in `CLAIMS`) with the source and **fails the replay** (exit 1, `verdict.json`) on any mismatch.

Derived metrics:
- **NNH** = 1 / risk difference from the AE counts (participants affected / at risk, safety population).
  The 95% CI uses the Newcombe hybrid score method. When the CI crosses zero, it is reported as NNTH…∞…NNTB (Altman).
- **NNT (Kraemer–Kupfer)** = 1 / (2·Φ(d/√2) − 1), with Cohen's d = posted difference / SD.
  The SD comes from the posted difference SE: SD = SE / √(1/n₁ + 1/n₂). This NNT is the number of
  patients treated for one more patient to fare better than a random placebo patient.
- **LHH** = NNH / NNT (Citrome). LHH > 1 means benefit is more likely than the harm. The crude range
  divides the NNH CI endpoints by the opposite NNT CI endpoints. It is **not** a confidence interval.

## Results (offline Docker replay, `westmarch-science:ci`, exit 0)

**Sample sizes.** Randomized: donanemab 860, placebo 876 (total 1,736). Safety population: 853 and 874.
Completed: 622 (72.3%) and 698 (79.7%). Discontinued for an adverse event: 50 and 21.

**Efficacy (MMRM LS mean change at week 76).**

| Endpoint | Donanemab | Placebo | Diff (95% CI) | Relative slowing | d | NNT (KK) |
|---|---|---|---|---|---|---|
| iADRS, overall (**primary**) n=775/824 | −10.19 | −13.11 | 2.92 (1.508, 4.331), p<0.001 | 22.3% (≈11.5–33.0%) | 0.203 | 8.76 (5.93–16.93) |
| iADRS, intermediate tau (**primary**) n=533/560 | −6.02 | −9.27 | 3.25 (1.883, 4.618) | 35.1% | 0.281 | 6.35 |
| CDR-SB, overall n=794/838 | 1.72 | 2.42 | −0.70 (−0.95, −0.45), p<0.001 | 28.9% (≈18.6–39.3%) | 0.273 | **6.53 (4.84–10.13)** |
| CDR-SB, intermediate tau n=546/569 | 1.20 | 1.88 | −0.67 (−0.95, −0.40) | 35.6% | 0.285 | 6.27 |
| Amyloid PET (centiloids) | −87.03 | −0.67 | −86.37 (−88.87, −83.87) | | | |
| Tau PET SUVR (**null**) | | | −0.0041 (−0.0148, 0.0066), p=0.4522 | | | |
| Whole-brain volume (cm³) | −27.46 | −20.79 | −6.66 (−7.76, −5.56): **more** loss on drug | | | |

**Harms (posted AE tables, safety population).**

| Outcome | Donanemab | Placebo | RD (95% CI) | NNH (95% CI) | LHH vs CDR-SB NNT (crude range) |
|---|---|---|---|---|---|
| ARIA-E (non-serious term) | 200/853 (23.4%) | 17/874 (1.9%) | 21.5% (18.5–24.5) | **4.65 (4.07–5.39)** | **0.71 (0.40–1.11)** |
| ARIA-E, any (upper bound 200+13) | 213/853 | 17/874 | 23.0% | 4.34 (3.83–5.00) | 0.66 (0.38–1.03) |
| ARIA-E (serious) | 13/853 (1.5%) | 0/874 | 1.52% (0.76–2.59) | **65.6 (38.6–132.3)** | **10.0 (3.8–27.3)** |
| ARIA-H microhaemorrhage/haemosiderin | 166/853 (19.5%) | 65/874 (7.4%) | 12.0% (8.9–15.2) | **8.32 (6.57–11.30)** | 1.27 (0.65–2.34) |
| Superficial siderosis | 58/853 (6.8%) | 10/874 (1.1%) | 5.7% (3.9–7.6) | 17.7 (13.1–25.8) | 2.71 (1.30–5.33) |
| ARIA-H, any (bounds) | 166–228/853 | 65–75/874 | 12.0–18.1% | 5.51–8.32 | 0.84–1.27 |
| Infusion-related reaction | 73/853 | 4/874 | 8.1% | 12.3 (9.8–16.0) | 1.89 (0.97–3.30) |
| Discontinued for AE (randomized) | 50/860 | 21/876 | 3.4% (1.6–5.4) | 29.3 (18.6–63.9) | 4.48 (1.84–13.2) |
| Serious AE, any | 148/853 | 138/874 | 1.6% (−1.9 to 5.1) | NNTH 19.7…∞…NNTB 51.3 | n/s |
| All-cause mortality | 16/853 (1.9%) | 10/874 (1.1%) | 0.73% (−0.46 to 1.99) | NNTH 50.2…∞…NNTB 218 | n/s |

**Sensitivity analyses.**
- The NNT from per-arm SEs (SD = SE·√n) is 6.83 for CDR-SB and 8.86 for iADRS.
- A normal-model threshold NNT to avoid CDR-SB worsening of at least 0.5, 1, 2 or 3 points is
  11.1, 10.0, 9.2 and 9.8. With these NNTs, LHH for ARIA-E falls to about 0.42–0.50.
- For any ARIA-E or any ARIA-H, the result gives bounds rather than a point estimate, because
  the overlap between the AE terms is not posted.

**Source observations.**
- The baseline tau-category percentages use non-missing denominators: 859/860 and 875/876 participants have a known tau category.
- The safety population (853/874) is the denominator for all AE rows. Discontinuation for AE uses the randomized counts.
- There are 25 deaths in disposition and 26 in all-cause mortality; the record explains the one-death gap (a death during follow-up).

## Limits

- Benefit is summarised from posted LS means and SEs only. The Kraemer–Kupfer NNT assumes normal
  change scores with a common SD. It is not a responder NNT, and it is not clinical meaningfulness.
  CDR-SB is ordinal and has many ties at zero change, so this NNT is probably optimistic.
- The SD implied by the covariate-adjusted MMRM SE could be biased in either direction.
  Adjustment shrinks the residual SD, while week-76 missingness inflates it. d and the NNT could
  move by about 20% or more.
- The AE counts are investigator-reported MedDRA terms, not MRI-surveillance ARIA incidence. The
  published trial report gives MRI-defined rates, and those were **not** checked here. The MRI-defined
  ARIA-H rate may exceed the AE-table upper bound given here; that is unverified. The non-serious
  table uses a 5% frequency threshold.
- LHH sets an event harm against a distribution-based benefit. It is only a heuristic for risk and
  benefit, not a utility analysis. ARIA-E is mostly asymptomatic, while the serious ARIA-E row is
  closer to a clinically important harm.
- APOE ε4 strata, symptomatic-ARIA counts and ARIA-related deaths are not in the posted record, so they are not analysed.

## Review

An attested Noldor session (`noldor-cnsa2-summary-v1`, `claude-opus-5-5`, reasoning effort high,
receipt `f81e8b00c4b4f845187b56b4410407c12820389830efeb3409715a712ffa5683`) reviewed revision
`136a6ef7`. It recomputed every derived metric and they matched. Its stance was *support* for the
narrow claim. It flagged one overstatement: that LHH 0.71 showed ARIA-E harm outweighing benefit.
This revision corrects that by adding the crude LHH range and its "spans 1" flag to `audit.py` and
rewording the claim.

## Cheapest independent test and kill condition

- **Test:** pin `ctgov` / `NCT04437511` (raw ClinicalTrials.gov v2 JSON). Then recompute the ARIA-E
  and ARIA-H AE counts, their denominators, and the CDR-SB and iADRS LS means, SEs and CIs from
  `resultsSection`.
- **Kill:** any mismatch with the 8 claimed value groups kills the claim. Separately, the LHH < 1
  conclusion for ARIA-E dies if the true SD of the individual-level CDR-SB change is below about 1.81
  (the implied SD is 2.56). Below that SD, d rises above 0.386, the Kraemer–Kupfer NNT falls below
  4.65, and the LHH point estimate for ARIA-E exceeds 1. The serious-ARIA-E conclusion (LHH > 1)
  dies only if the CDR-SB effect falls below d ≈ 0.027, about one tenth of the current d (0.273).

## Reproduce

```
WESTMARCH_SANDBOX_IMAGE=westmarch-science:ci westmarch check work/01/n_01m9f7vd5fdnpnsqbvnng5j1fw
```

Outputs: `result.json` (sha256 `c7195d61aebab62c5e8a5c1dfd9ddb0b26f4ffa7662781bc04369814db1cb765`),
`nnh_table.csv` (sha256 `ed88054958cfd36816271a13c690b25bec6360534926087127929e54ffa356b2`), and
`donanemab-benefit-vs-harm.svg`. The host Python 3.12 run and the Docker run produce byte-identical files.
