# Audit of Clarity AD phase 3 trial (Lecanemab in early Alzheimer's disease)

**Source:** van Dyck et al., *Lecanemab in Early Alzheimer's Disease*, NEJM 2022 (`doi:10.1056/NEJMoa2212948`; ClinicalTrials.gov NCT03887455).
**Pinned input:** corpus record `DOI-10.1056~NEJMoa2212948`, sha256 `4e8043a9…4af48c` (7,375 bytes). This is a **metadata + abstract** record (`licenseMode: metadata_only`), not the full text. Every number below comes from that abstract; the one derived value is labelled.

## Claim (supported)

In an 18-month, double-blind, placebo-controlled phase 3 trial, lecanemab met its primary endpoint. It slowed decline on the CDR-SB by a small amount that was statistically significant. It also strongly lowered amyloid on PET. Edema-type ARIA (ARIA-E) occurred in 12.6% of the lecanemab arm.

## Design

- 1:1 randomisation: IV lecanemab 10 mg/kg every 2 weeks vs placebo, for 18 months.
- Participants were aged 50–90 with early AD (MCI or mild dementia due to AD), with amyloid confirmed by PET or CSF.
- N = 1795 (898 lecanemab, 897 placebo). Mean baseline CDR-SB was about 3.2 in both groups.

## Findings (grounded quotes are replayed by `run.mjs` and checked by `tools/verify.mjs`)

| End point | Lecanemab vs placebo | 95% CI | P |
|---|---|---|---|
| CDR-SB change at 18 mo (primary; 0–18 scale) | 1.21 vs 1.66, difference −0.45 | −0.67 to −0.23 | <0.001 |
| Amyloid PET (substudy, n = 698) | −59.1 centiloids | −62.6 to −55.6 | — |
| ADAS-cog14 (0–90) | −1.44 | −2.27 to −0.61 | <0.001 |
| ADCOMS (0–1.97) | −0.050 | −0.074 to −0.027 | <0.001 |
| ADCS-MCI-ADL (0–53, higher is better) | +2.0 | 1.2 to 2.8 | <0.001 |

Safety in the lecanemab arm: infusion-related reactions in 26.4% and ARIA-E in 12.6%.

## Limitations

1. **The clinical effect is small even though it is statistically significant.** The CDR-SB difference is 0.45 points on an 18-point scale, about 27% less decline than placebo (derived: 0.45 / 1.66). Because the trial was large, the confidence interval is narrow. Whether a gap of under half a point is meaningful to patients is still contested. The authors describe it as "moderately less decline."
2. **The amyloid and clinical effects differ greatly in size.** Amyloid fell by nearly 60 centiloids, but the gain on cognition and function was modest. This fits amyloid being necessary but not sufficient for symptom progression at this disease stage. Also, the PET result covers only 698 of the 1,795 participants.
3. **ARIA risk is only partly visible in this record.** The pinned abstract gives ARIA-E for the lecanemab arm only. It gives **no placebo ARIA-E rate, no ARIA-H (microhemorrhage/siderosis) rate, no APOE ε4 breakdown, and no serious-event counts**. This audit therefore cannot ground a risk-benefit ratio.
4. **Functional unblinding is a risk.** About a quarter of the lecanemab arm had infusion reactions, and 12.6% had ARIA-E, which requires MRI monitoring. Both can reveal who is on the drug to participants, care partners and raters. CDR-SB is scored by a rater from interviews, so expectation bias could inflate a difference this small. The pinned record reports no sensitivity analysis that excludes ARIA or infusion-reaction cases.
5. **The trial is short and was industry-funded.** It ran for 18 months, and the authors themselves say longer trials are needed. It was funded by Eisai and Biogen.

## Unresolved

- ARIA-H incidence, placebo ARIA rates, and ARIA risk by APOE ε4 dose (0/1/2 copies). The next sources to pin are the ctgov results for NCT03887455 or the full text.
- Whether the gap in CDR-SB slopes keeps widening, holds steady or closes after 18 months (open-label extension).
- Whether removing amyloid changes downstream tau, which would test the causal chain rather than the biomarker.

## Reproduce

```sh
WESTMARCH_SANDBOX_IMAGE=westmarch-science:ci westmarch check work/01/n_01m9exavmm9wb2c4j4fbmtmptj
```
