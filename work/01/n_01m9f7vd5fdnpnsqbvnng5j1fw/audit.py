"""Audit the TRAILBLAZER-ALZ 2 (NCT04437511) posted results from the pinned corpus record.

Reads the pinned Westmarch corpus JSON for NCT04437511 from /inputs, extracts every number
used below from verbatim lines of that record, checks the record's internal arithmetic, and
derives benefit/harm metrics:

* exact risk differences and NNH (Newcombe hybrid-score 95% CI) from the posted AE counts;
* a Kraemer-Kupfer NNT for the continuous CDR-SB and iADRS endpoints (assumption-laden,
  see `assumptions` in the output);
* Citrome's likelihood to be helped or harmed, LHH = NNH / NNT.

Stdlib only. Writes /out/result.json, /out/nnh_table.csv and /out/donanemab-benefit-vs-harm.svg.
Exits non-zero, and writes /out/verdict.json with outcome "fail", when a quote is missing or a
claimed value differs.
"""
import csv
import hashlib
import io
import json
import math
import pathlib
import re
import statistics
import sys

# Isolated Python omits the script directory. Load the companion from this shard.
sys.path.append(str(pathlib.Path(__file__).resolve().parent))
from plot import write_benefit_harm_chart

NCT = "NCT04437511"
Z = statistics.NormalDist().inv_cdf(0.975)
PHI = statistics.NormalDist().cdf

# Values this Lego claims. The replay fails if the pinned text says anything else.
CLAIMS = {
    "randomized": {"donanemab": 860, "placebo": 876, "total": 1736},
    "safety_population": {"donanemab": 853, "placebo": 874},
    "iadrs_overall": {"n_drug": 775, "n_placebo": 824, "drug": -10.19, "placebo": -13.11,
                      "diff": 2.92, "se": 0.72, "ci": [1.508, 4.331]},
    "cdrsb_overall": {"n_drug": 794, "n_placebo": 838, "drug": 1.72, "placebo": 2.42,
                      "diff": -0.70, "se": 0.127, "ci": [-0.95, -0.45]},
    "aria_e_nonserious": [200, 853, 17, 874],
    "aria_e_serious": [13, 853, 0, 874],
    "aria_h_microhaemorrhage_nonserious": [166, 853, 65, 874],
    "superficial_siderosis_nonserious": [58, 853, 10, 874],
}


class AuditError(Exception):
    pass


def fail(out, message):
    out.mkdir(parents=True, exist_ok=True)
    (out / "verdict.json").write_text(json.dumps({"outcome": "fail", "summary": message}))
    print("AUDIT FAILED: " + message, file=sys.stderr)
    sys.exit(1)


def load_record(inputs):
    manifest = json.loads((inputs / "manifest.json").read_text())
    matches = [m for m in manifest if m.get("canonicalId") == NCT and m.get("archiveId") == "corpus"]
    if len(matches) != 1:
        raise AuditError(f"expected exactly one corpus input for {NCT}, found {len(matches)}")
    lock = matches[0]
    data = (inputs / lock["sha256"]).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != lock["sha256"]:
        raise AuditError("pinned input bytes differ from inputs.lock sha256")
    record = json.loads(data)
    if record.get("universalId") != NCT or record.get("registry") != "clinicaltrials":
        raise AuditError("pinned record is not the ClinicalTrials.gov record for " + NCT)
    return lock, digest, len(data), record


class Source:
    """Paragraph index with exact-line extraction. Every extracted value keeps its verbatim line."""

    def __init__(self, record):
        self.paragraphs = {}
        for section in record.get("sections", []):
            for paragraph in section.get("paragraphs", []):
                if paragraph["id"] in self.paragraphs:
                    raise AuditError("duplicate paragraph id " + paragraph["id"])
                self.paragraphs[paragraph["id"]] = paragraph["text"]
        self.quotes = []

    def line(self, pid, pattern, label):
        text = self.paragraphs.get(pid)
        if text is None:
            raise AuditError("missing paragraph " + pid)
        found = [m for m in re.finditer(pattern, text, flags=re.M)]
        if len(found) != 1:
            raise AuditError(f"{label}: expected one match in {pid}, found {len(found)}")
        match = found[0]
        start = text.rfind("\n", 0, match.start()) + 1
        end = text.find("\n", match.end())
        verbatim = text[start:end if end != -1 else len(text)]
        if verbatim not in text:
            raise AuditError("internal: quote not in source")
        self.quotes.append({"label": label, "paragraphId": pid, "quote": verbatim,
                            "quoteSha256": hashlib.sha256(verbatim.encode()).hexdigest()})
        return match


NUM = r"(-?\d+(?:\.\d+)?)"


def endpoint(src, pid, title, label):
    src.line(pid, r"^\[(?:PRIMARY|SECONDARY) #\d+\] " + re.escape(title) + "$", label + ":title")
    n = src.line(pid, r"^Analyzed Denominators — Participants: Donanemab n=(\d+) \| Placebo n=(\d+)$", label + ":n")
    arms = src.line(pid, r"^Arm Values: Donanemab: " + NUM + r" ± " + NUM + r" \| Placebo: " + NUM + r" ± " + NUM + "$",
                    label + ":arms")
    stat = src.line(pid, r"LS Mean change difference \(Final Values\) = " + NUM + r"; SE = " + NUM +
                    r"; 95% 2-sided CI \[" + NUM + ", " + NUM + r"\]; p = (<?[\d.]+)$", label + ":analysis")
    return {"n_drug": int(n[1]), "n_placebo": int(n[2]),
            "drug": float(arms[1]), "drug_se": float(arms[2]),
            "placebo": float(arms[3]), "placebo_se": float(arms[4]),
            "diff": float(stat[1]), "se": float(stat[2]), "ci": [float(stat[3]), float(stat[4])], "p": stat[5],
            "_half": {"drug": half_unit(arms[1]), "placebo": half_unit(arms[3]), "diff": half_unit(stat[1]),
                      "se": half_unit(stat[2]), "ci": max(half_unit(stat[3]), half_unit(stat[4]))}}


def half_unit(text):
    """Half of the last reported decimal place: the rounding error a posted value can carry."""
    decimals = len(text.split(".")[1]) if "." in text else 0
    return 0.5 * 10 ** -decimals


def ae_line(src, pid, term, label):
    m = src.line(pid, r"^- " + re.escape(term) + r" \[[^\]]+\]: Donanemab: (\d+)/(\d+) \(([\d.]+)%\)(?:, \d+ ev)? \| "
                 r"Placebo: (\d+)/(\d+) \(([\d.]+)%\)(?:, \d+ ev)?$", label)
    return {"a": int(m[1]), "n1": int(m[2]), "pct1": float(m[3]), "c": int(m[4]), "n2": int(m[5]), "pct2": float(m[6])}


def wilson(x, n):
    p = x / n
    denom = 1 + Z * Z / n
    centre = (p + Z * Z / (2 * n)) / denom
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / denom
    return centre - half, centre + half


def risk_difference(a, n1, c, n2):
    """Newcombe (1998) method 10 hybrid-score CI for p1 - p2, with NNH per Altman (1998)."""
    p1, p2 = a / n1, c / n2
    l1, u1 = wilson(a, n1)
    l2, u2 = wilson(c, n2)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    out = {"drug": f"{a}/{n1}", "placebo": f"{c}/{n2}", "riskDrug": round(p1, 5), "riskPlacebo": round(p2, 5),
           "riskDifference": round(d, 5), "rdCi95": [round(lo, 5), round(hi, 5)],
           "relativeRisk": round(p1 / p2, 3) if c else None}
    if d > 0:
        out["nnh"] = round(1 / d, 2)
    if lo > 0:
        out["nnhCi95"] = [round(1 / hi, 2), round(1 / lo, 2)]
        out["significant"] = True
    else:
        out["nnhCi95"] = None
        out["significant"] = False
        out["ciNote"] = (f"95% CI spans no difference: NNTH {round(1 / hi, 1)} to infinity to "
                         f"NNTB {round(1 / abs(lo), 1)}" if lo < 0 < hi else "CI does not exclude zero")
    return out


def kraemer_kupfer_nnt(d):
    """NNT = 1 / (2*AUC - 1), AUC = Phi(d / sqrt 2): P(random treated patient fares better than random control)."""
    return 1 / (2 * PHI(d / math.sqrt(2)) - 1)


def threshold_nnt(mean_drug, mean_placebo, sd, threshold):
    """NNT to avoid worsening >= threshold points under a normal model with common SD."""
    p_drug = 1 - PHI((threshold - mean_drug) / sd)
    p_placebo = 1 - PHI((threshold - mean_placebo) / sd)
    return {"thresholdPoints": threshold, "pWorseDrug": round(p_drug, 4), "pWorsePlacebo": round(p_placebo, 4),
            "riskDifference": round(p_placebo - p_drug, 4), "nnt": round(1 / (p_placebo - p_drug), 2)}


def benefit(ep, higher_is_better):
    """Standardised effect from the posted MMRM difference and its SE."""
    sd_from_diff = ep["se"] / math.sqrt(1 / ep["n_drug"] + 1 / ep["n_placebo"])
    # Per-arm SD = SE * sqrt(n), so per-arm variance = SE^2 * n; pool by n.
    var_drug = ep["drug_se"] ** 2 * ep["n_drug"]
    var_placebo = ep["placebo_se"] ** 2 * ep["n_placebo"]
    sd_from_arms = math.sqrt((var_drug * ep["n_drug"] + var_placebo * ep["n_placebo"]) / (ep["n_drug"] + ep["n_placebo"]))
    effect = ep["diff"] if higher_is_better else -ep["diff"]
    ci = sorted(v if higher_is_better else -v for v in ep["ci"])
    d = effect / sd_from_diff
    d_arms = effect / sd_from_arms
    decline_placebo = abs(ep["placebo"])
    return {
        "relativeSlowing": round(effect / decline_placebo, 4),
        "relativeSlowingCi95Approx": [round(ci[0] / decline_placebo, 4), round(ci[1] / decline_placebo, 4)],
        "impliedSdFromDiffSe": round(sd_from_diff, 3),
        "impliedSdFromArmSes": round(sd_from_arms, 3),
        "cohensD": round(d, 4),
        "cohensDCi95": [round(ci[0] / sd_from_diff, 4), round(ci[1] / sd_from_diff, 4)],
        "nntKraemerKupfer": round(kraemer_kupfer_nnt(d), 2),
        "nntKraemerKupferCi95": [round(kraemer_kupfer_nnt(ci[1] / sd_from_diff), 2),
                                 round(kraemer_kupfer_nnt(ci[0] / sd_from_diff), 2)],
        "nntKraemerKupferArmSdSensitivity": round(kraemer_kupfer_nnt(d_arms), 2),
    }, sd_from_diff


def pct_ok(x, n, stated):
    return abs(round(100 * x / n + 1e-9, 1) - stated) < 1e-6


def main():
    inputs = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/inputs")
    out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "/out")
    try:
        lock, digest, size, record = load_record(inputs)
        src = Source(record)
        checks = []

        def check(name, ok, detail):
            checks.append({"check": name, "pass": bool(ok), "detail": detail})

        # Identity and design.
        src.line("sec-abstract-p2", r"TRAILBLAZER-ALZ 2 is a Phase 3, double-blind, placebo-controlled study", "design")
        enrol = src.line("sec-protocol-p1", r"^Enrollment: (\d+) participants \(ACTUAL\)$", "enrollment")
        src.line("sec-protocol-p2", r"^- Donanemab \(EXPERIMENTAL\) \[Drug: Donanemab\]: Participants received 700 milligram "
                 r"\(mg\) Donanemab every 4 weeks \(Q4W\) x 3 doses, then 1400 mg Q4W .*$", "dosing")

        # Participant flow.
        started = src.line("sec-flow-p2", r"^- STARTED: Donanemab: (\d+) \| Placebo: (\d+) \| Total: (\d+)$", "randomized")
        safety = src.line("sec-flow-p2", r"^- Received at Least One Dose of Drug \(Safety Population\): Donanemab: (\d+) "
                          r"\(([\d.]+)%\) \| Placebo: (\d+) \(([\d.]+)%\) \| Total: (\d+) \(([\d.]+)%\)$", "safety_population")
        done = src.line("sec-flow-p2", r"^- COMPLETED: Donanemab: (\d+) \(([\d.]+)%\) \| Placebo: (\d+) \(([\d.]+)%\) .*$",
                        "completed")
        notdone = src.line("sec-flow-p2", r"^- NOT COMPLETED: Donanemab: (\d+) .*\| Placebo: (\d+) .*$", "not_completed")
        flow = src.paragraphs["sec-flow-p2"]
        reasons = re.findall(r"^\* ([^:]+): Donanemab: (\d+) \| Placebo: (\d+) \(Total: (\d+)\)$", flow, flags=re.M)
        ae_dc = src.line("sec-flow-p2", r"^\* Adverse Event: Donanemab: (\d+) \| Placebo: (\d+) \(Total: \d+\)$",
                         "discontinued_adverse_event")
        n_rand = [int(started[1]), int(started[2])]
        n_safe = [int(safety[1]), int(safety[3])]
        check("randomized arms sum to total", sum(n_rand) == int(started[3]) == int(enrol[1]),
              f"{n_rand[0]} + {n_rand[1]} = {started[3]}; enrollment {enrol[1]}")
        check("completed + not completed = randomized (each arm)",
              int(done[1]) + int(notdone[1]) == n_rand[0] and int(done[3]) + int(notdone[2]) == n_rand[1],
              f"{done[1]}+{notdone[1]}, {done[3]}+{notdone[2]}")
        check("dropout reasons sum to not completed (each arm)",
              sum(int(r[1]) for r in reasons) == int(notdone[1]) and sum(int(r[2]) for r in reasons) == int(notdone[2]) and
              all(int(r[1]) + int(r[2]) == int(r[3]) for r in reasons),
              f"{len(reasons)} reasons: {sum(int(r[1]) for r in reasons)} / {sum(int(r[2]) for r in reasons)}")
        check("completion percentages match counts", pct_ok(int(done[1]), n_rand[0], float(done[2])) and
              pct_ok(int(done[3]), n_rand[1], float(done[4])), f"{done[1]}/{n_rand[0]}, {done[3]}/{n_rand[1]}")
        check("safety-population percentages match counts", pct_ok(n_safe[0], n_rand[0], float(safety[2])) and
              pct_ok(n_safe[1], n_rand[1], float(safety[4])), f"{n_safe[0]}/{n_rand[0]}, {n_safe[1]}/{n_rand[1]}")

        # Baseline tau strata: percentages use the non-missing denominator.
        tau = src.line("sec-baseline-p1", r"^  - Intermediate \(Low-medium\): Donanemab: (\d+) \(([\d.]+)%\) \| Placebo: (\d+) "
                       r"\(([\d.]+)%\) \| Total: (\d+) \(([\d.]+)%\)$", "baseline_intermediate_tau")
        tau_hi = src.line("sec-baseline-p1", r"^  - High: Donanemab: (\d+) \(([\d.]+)%\) \| Placebo: (\d+) \(([\d.]+)%\) "
                          r"\| Total: (\d+) \(([\d.]+)%\)$", "baseline_high_tau")
        tau_known = [int(tau[1]) + int(tau_hi[1]), int(tau[3]) + int(tau_hi[3])]
        check("tau strata percentages use non-missing denominators",
              pct_ok(int(tau[1]), tau_known[0], float(tau[2])) and pct_ok(int(tau[3]), tau_known[1], float(tau[4])),
              f"tau category known for {tau_known[0]}/{n_rand[0]} donanemab, {tau_known[1]}/{n_rand[1]} placebo")

        # Efficacy endpoints.
        eps = {
            "iadrs_overall": endpoint(src, "sec-results-p1", "Change From Baseline on the Integrated Alzheimer's Disease "
                                      "Rating Scale (iADRS) (Overall Population)", "iadrs_overall"),
            "iadrs_intermediate_tau": endpoint(src, "sec-results-p2", "Change From Baseline on the Integrated Alzheimer's "
                                               "Disease Rating Scale (iADRS) (Intermediate (Low-medium) Tau Population)",
                                               "iadrs_intermediate_tau"),
            "cdrsb_overall": endpoint(src, "sec-results-p7", "Change From Baseline on the Clinical Dementia Rating Scale-Sum "
                                      "of Boxes (CDR-SB) (Overall Population)", "cdrsb_overall"),
            "cdrsb_intermediate_tau": endpoint(src, "sec-results-p8", "Change From Baseline on the Clinical Dementia Rating "
                                               "Scale-Sum of Boxes (CDR-SB) (Intermediate (Low-medium) Tau Population)",
                                               "cdrsb_intermediate_tau"),
            "amyloid_pet_centiloids": endpoint(src, "sec-results-p11", "Change From Baseline in Brain Amyloid Plaque "
                                               "Deposition as Measured by Amyloid Positron Emission Tomography (PET) Scan",
                                               "amyloid_pet"),
            "tau_pet_suvr": None,
        }
        tau_pet = src.line("sec-results-p12", r"LS Mean change difference \(Final Values\) = " + NUM + r"; 95% 2-sided CI \[" +
                           NUM + ", " + NUM + r"\]; p = ([\d.]+)$", "tau_pet_null")
        eps["tau_pet_suvr"] = {"diff": float(tau_pet[1]), "ci": [float(tau_pet[2]), float(tau_pet[3])], "p": tau_pet[4]}
        brain = src.line("sec-results-p13", r"LS Mean change difference \(Final Values\) = " + NUM + r"; SE = " + NUM +
                         r"; 95% 2-sided CI \[" + NUM + ", " + NUM + r"\]; p = (<?[\d.]+) \| Spec: Bilateral Whole Brain$",
                         "whole_brain_volume")
        eps["whole_brain_volume_cm3"] = {"diff": float(brain[1]), "se": float(brain[2]),
                                         "ci": [float(brain[3]), float(brain[4])], "p": brain[5]}
        for key in ("iadrs_overall", "iadrs_intermediate_tau", "cdrsb_overall", "cdrsb_intermediate_tau",
                    "amyloid_pet_centiloids"):
            ep = eps[key]
            h = ep.pop("_half")
            arm_diff = ep["drug"] - ep["placebo"]
            tol = h["drug"] + h["placebo"] + h["diff"] + 1e-9
            check(f"{key}: posted difference matches arm LS means within rounding", abs(arm_diff - ep["diff"]) <= tol,
                  f"{ep['drug']} - ({ep['placebo']}) = {arm_diff:.3f} vs posted {ep['diff']} (tol {tol:.4f})")
            lo, hi = ep["diff"] - Z * ep["se"], ep["diff"] + Z * ep["se"]
            tol = h["ci"] + h["diff"] + Z * h["se"] + 1e-9
            dev = max(abs(lo - ep["ci"][0]), abs(hi - ep["ci"][1]))
            check(f"{key}: 95% CI equals diff +/- 1.96*SE within rounding", dev <= tol,
                  f"[{lo:.3f}, {hi:.3f}] vs posted {ep['ci']} (max dev {dev:.4f}, tol {tol:.4f})")
        for key in ("tau_pet_suvr", "whole_brain_volume_cm3"):
            eps[key].pop("_half", None)

        # Harms: posted AE tables (participants affected / at risk, safety population).
        totals = src.line("sec-adverse-p1", r"^All-Cause Mortality: Donanemab: (\d+)/(\d+) \(([\d.]+)%\) \| Placebo: (\d+)/(\d+) "
                          r"\(([\d.]+)%\)$", "all_cause_mortality")
        sae = src.line("sec-adverse-p1", r"^Total Serious Adverse Events \(Affected/At Risk\): Donanemab: (\d+)/(\d+) "
                       r"\(([\d.]+)%\) \| Placebo: (\d+)/(\d+) \(([\d.]+)%\)$", "total_serious_ae")
        harms = {
            "aria_e_nonserious": ae_line(src, "sec-adverse-p3", "Amyloid related imaging abnormality-oedema/effusion",
                                         "aria_e_nonserious"),
            "aria_e_serious": ae_line(src, "sec-adverse-p2", "Amyloid related imaging abnormality-oedema/effusion",
                                      "aria_e_serious"),
            "aria_h_microhaemorrhage_nonserious": ae_line(
                src, "sec-adverse-p3", "Amyloid related imaging abnormality-microhaemorrhages and haemosiderin deposits",
                "aria_h_microhaemorrhage_nonserious"),
            "aria_h_microhaemorrhage_serious": ae_line(
                src, "sec-adverse-p2", "Amyloid related imaging abnormality-microhaemorrhages and haemosiderin deposits",
                "aria_h_microhaemorrhage_serious"),
            "superficial_siderosis_nonserious": ae_line(src, "sec-adverse-p3", "Superficial siderosis of central nervous "
                                                        "system", "superficial_siderosis_nonserious"),
            "infusion_related_reaction_nonserious": ae_line(src, "sec-adverse-p3", "Infusion related reaction",
                                                            "infusion_related_reaction"),
            "headache_nonserious": ae_line(src, "sec-adverse-p3", "Headache", "headache"),
            "total_serious_ae": {"a": int(sae[1]), "n1": int(sae[2]), "pct1": float(sae[3]),
                                 "c": int(sae[4]), "n2": int(sae[5]), "pct2": float(sae[6])},
            "all_cause_mortality": {"a": int(totals[1]), "n1": int(totals[2]), "pct1": float(totals[3]),
                                    "c": int(totals[4]), "n2": int(totals[5]), "pct2": float(totals[6])},
            "discontinued_for_adverse_event": {"a": int(ae_dc[1]), "n1": n_rand[0], "c": int(ae_dc[2]), "n2": n_rand[1]},
        }
        for key, h in harms.items():
            if "pct1" in h:
                check(f"{key}: percentages match counts", pct_ok(h["a"], h["n1"], h["pct1"]) and
                      pct_ok(h["c"], h["n2"], h["pct2"]), f"{h['a']}/{h['n1']} ({h['pct1']}%), {h['c']}/{h['n2']} ({h['pct2']}%)")
            if key != "discontinued_for_adverse_event":
                check(f"{key}: denominators equal the safety population", [h["n1"], h["n2"]] == n_safe,
                      f"{h['n1']}/{h['n2']} vs {n_safe}")

        # Claimed values.
        mismatches = []
        observed = {
            "randomized": {"donanemab": n_rand[0], "placebo": n_rand[1], "total": int(started[3])},
            "safety_population": {"donanemab": n_safe[0], "placebo": n_safe[1]},
        }
        for key in ("iadrs_overall", "cdrsb_overall"):
            observed[key] = {k: eps[key][k] for k in CLAIMS[key]}
        for key in ("aria_e_nonserious", "aria_e_serious", "aria_h_microhaemorrhage_nonserious",
                    "superficial_siderosis_nonserious"):
            h = harms[key]
            observed[key] = [h["a"], h["n1"], h["c"], h["n2"]]
        for key, value in CLAIMS.items():
            if observed[key] != value:
                mismatches.append({"claim": key, "claimed": value, "observed": observed[key]})
        if mismatches:
            raise AuditError("claimed values differ from pinned source: " + json.dumps(mismatches))

        failed_checks = [c for c in checks if not c["pass"]]

        # Benefit.
        benefits = {}
        cdr_sd = None
        for key, higher in (("iadrs_overall", True), ("iadrs_intermediate_tau", True),
                            ("cdrsb_overall", False), ("cdrsb_intermediate_tau", False)):
            benefits[key], sd = benefit(eps[key], higher)
            if key == "cdrsb_overall":
                cdr_sd = sd
        cdr = eps["cdrsb_overall"]
        threshold_sensitivity = [threshold_nnt(cdr["drug"], cdr["placebo"], cdr_sd, t) for t in (0.5, 1.0, 2.0, 3.0)]

        # Harm.
        rd = {key: risk_difference(h["a"], h["n1"], h["c"], h["n2"]) for key, h in harms.items()}
        e_lo, e_hi = harms["aria_e_nonserious"], harms["aria_e_serious"]
        rd["aria_e_any_upper_bound"] = risk_difference(min(e_lo["a"] + e_hi["a"], e_lo["n1"]), e_lo["n1"],
                                                       min(e_lo["c"] + e_hi["c"], e_lo["n2"]), e_lo["n2"])
        mh, ss = harms["aria_h_microhaemorrhage_nonserious"], harms["superficial_siderosis_nonserious"]
        mhs = harms["aria_h_microhaemorrhage_serious"]
        rd["aria_h_any_lower_bound"] = risk_difference(max(mh["a"], ss["a"], mhs["a"]), mh["n1"],
                                                       max(mh["c"], ss["c"], mhs["c"]), mh["n2"])
        rd["aria_h_any_upper_bound"] = risk_difference(min(mh["a"] + ss["a"] + mhs["a"], mh["n1"]), mh["n1"],
                                                       min(mh["c"] + ss["c"] + mhs["c"], mh["n2"]), mh["n2"])

        nnt_cdr = benefits["cdrsb_overall"]["nntKraemerKupfer"]
        nnt_iadrs = benefits["iadrs_overall"]["nntKraemerKupfer"]
        nnt_cdr_lo, nnt_cdr_hi = benefits["cdrsb_overall"]["nntKraemerKupferCi95"]
        lhh = {}
        for key in ("aria_e_nonserious", "aria_e_any_upper_bound", "aria_e_serious", "aria_h_microhaemorrhage_nonserious",
                    "aria_h_any_lower_bound", "aria_h_any_upper_bound", "superficial_siderosis_nonserious",
                    "infusion_related_reaction_nonserious", "discontinued_for_adverse_event"):
            nnh = rd[key].get("nnh")
            lhh[key] = {"nnh": nnh, "lhhVsCdrsbNnt": round(nnh / nnt_cdr, 3), "lhhVsIadrsNnt": round(nnh / nnt_iadrs, 3)}
            ci = rd[key].get("nnhCi95")
            if ci:
                # Crude range from CI endpoints (not a CI): least favourable NNH/most favourable NNT and vice versa.
                lo, hi = round(ci[0] / nnt_cdr_hi, 3), round(ci[1] / nnt_cdr_lo, 3)
                lhh[key]["lhhVsCdrsbCrudeRange"] = [lo, hi]
                lhh[key]["lhhCrudeRangeSpansOne"] = lo < 1 < hi

        result = {
            "schema": "westmarch.trial-benefit-harm-audit/v1",
            "trial": {"nct": NCT, "name": "TRAILBLAZER-ALZ 2", "drug": "donanemab", "phase": 3,
                      "title": record.get("title"), "resultsFirstPosted": record.get("publishedDate"),
                      "sourceUrl": record.get("sourceUrl")},
            "input": {"archiveId": lock["archiveId"], "canonicalId": lock["canonicalId"], "sha256": digest,
                      "bytes": size, "upstreamRecordSha256": record.get("sha256"), "fetchedVia": record.get("fetchedVia"),
                      "fetchedAt": record.get("fetchedAt")},
            "sampleSizes": {"randomized": observed["randomized"], "safetyPopulation": observed["safety_population"],
                            "completed": {"donanemab": int(done[1]), "placebo": int(done[3])},
                            "tauCategoryKnown": {"donanemab": tau_known[0], "placebo": tau_known[1]}},
            "efficacy": eps,
            "benefit": benefits,
            "cdrsbThresholdNntSensitivity": threshold_sensitivity,
            "harms": rd,
            "likelihoodHelpedVsHarmed": lhh,
            "headline": {
                "primaryIadrsDiff": eps["iadrs_overall"]["diff"],
                "primaryIadrsRelativeSlowing": benefits["iadrs_overall"]["relativeSlowing"],
                "cdrsbDiff": cdr["diff"],
                "cdrsbRelativeSlowing": benefits["cdrsb_overall"]["relativeSlowing"],
                "nntCdrsbKraemerKupfer": nnt_cdr,
                "nntIadrsKraemerKupfer": nnt_iadrs,
                "nnhAriaE": rd["aria_e_nonserious"]["nnh"],
                "nnhAriaESerious": rd["aria_e_serious"]["nnh"],
                "nnhAriaHMicrohaemorrhage": rd["aria_h_microhaemorrhage_nonserious"]["nnh"],
                "nnhSuperficialSiderosis": rd["superficial_siderosis_nonserious"]["nnh"],
                "lhhAriaEVsCdrsb": lhh["aria_e_nonserious"]["lhhVsCdrsbNnt"],
                "lhhAriaEVsCdrsbCrudeRange": lhh["aria_e_nonserious"]["lhhVsCdrsbCrudeRange"],
                "lhhSeriousAriaEVsCdrsb": lhh["aria_e_serious"]["lhhVsCdrsbNnt"],
                "lhhSeriousAriaEVsCdrsbCrudeRange": lhh["aria_e_serious"]["lhhVsCdrsbCrudeRange"],
                "tauPetDiffNull": eps["tau_pet_suvr"],
                "wholeBrainVolumeDiffCm3": eps["whole_brain_volume_cm3"]["diff"],
            },
            "consistencyChecks": {"passed": len(checks) - len(failed_checks), "total": len(checks),
                                  "failed": failed_checks, "all": checks},
            "claimsVerified": {"verified": len(CLAIMS), "total": len(CLAIMS)},
            "quotes": src.quotes,
            "assumptions": [
                "Arm values are MMRM least-squares means with SE as posted; individual-level data are not available.",
                "Kraemer-Kupfer NNT treats the CDR-SB/iADRS change as normal with a common SD implied by the posted "
                "difference SE (SD = SE_diff / sqrt(1/n1 + 1/n2)); it is the number treated for one more patient to fare "
                "better than a random placebo patient, not a responder-based NNT.",
                "NNH uses ClinicalTrials.gov AE-table counts (MedDRA preferred terms, participants affected / at risk). "
                "These are investigator-reported AEs, not MRI-surveillance ARIA incidence; the non-serious table uses a "
                "5% frequency threshold.",
                "Any-ARIA-E and any-ARIA-H are bounded because the posted tables do not give the overlap between serious "
                "and non-serious terms or between microhaemorrhage and superficial siderosis terms.",
                "LHH = NNH / NNT compares an event-based harm with a distribution-based benefit and is only a heuristic. "
                "The LHH crude range combines CI endpoints and is not a confidence interval.",
                "CDR-SB is ordinal with many ties at zero change; the normal-model Kraemer-Kupfer NNT is probably "
                "optimistic, and the SD implied by a covariate-adjusted MMRM SE may be biased in either direction.",
            ],
        }
        out.mkdir(parents=True, exist_ok=True)
        (out / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        table = io.StringIO()
        writer = csv.writer(table, lineterminator="\n")
        writer.writerow(["outcome", "donanemab", "placebo", "risk_difference", "rd_ci95_lo", "rd_ci95_hi", "nnh",
                         "nnh_ci95_lo", "nnh_ci95_hi", "lhh_vs_cdrsb_nnt"])
        for key, r in rd.items():
            ci = r.get("nnhCi95") or ["", ""]
            writer.writerow([key, r["drug"], r["placebo"], r["riskDifference"], *r["rdCi95"], r.get("nnh", ""), *ci,
                             round(r["nnh"] / nnt_cdr, 3) if r.get("nnh") else ""])
        (out / "nnh_table.csv").write_text(table.getvalue())
        write_benefit_harm_chart(out / "donanemab-benefit-vs-harm.svg", result)
        print(json.dumps(result["headline"], indent=1))
        print(f"consistency checks: {len(checks) - len(failed_checks)}/{len(checks)} passed; "
              f"quotes verified: {len(src.quotes)}; claims verified: {len(CLAIMS)}/{len(CLAIMS)}")
    except (AuditError, KeyError, ValueError, OSError) as exc:
        fail(out, f"{type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
