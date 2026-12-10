"""Render a deterministic vector benefit-vs-harm chart from the audited trial results."""

from pathlib import Path
from xml.sax.saxutils import escape


def write_benefit_harm_chart(path: Path, result: dict) -> None:
    ss = result["sampleSizes"]
    n_total = ss["randomized"]["total"]
    n_safe_d = ss["safetyPopulation"]["donanemab"]
    n_safe_p = ss["safetyPopulation"]["placebo"]
    n_rand_d = ss["randomized"]["donanemab"]
    n_rand_p = ss["randomized"]["placebo"]
    cc = result["consistencyChecks"]
    harms = result["harms"]
    hl = result["headline"]
    eps = result["efficacy"]

    rows = (
        ("Brain Swelling (ARIA-E)", "Non-serious term", harms["aria_e_nonserious"]),
        ("Microbleeds (ARIA-H)", "Microhaemorrhage / haemosiderin", harms["aria_h_microhaemorrhage_nonserious"]),
        ("Infusion Reactions", "Infusion-related reaction", harms["infusion_related_reaction_nonserious"]),
        ("Stopped for Side Effects*", "Discontinued treatment (randomized)", harms["discontinued_for_adverse_event"]),
        ("Serious Brain Swelling", "Serious ARIA-E event", harms["aria_e_serious"]),
    )

    x_left, x_right = 236.0, 594.0
    max_pct = 28.0

    def x_pct(pct: float) -> float:
        return x_left + (pct / max_pct) * (x_right - x_left)

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="810" height="500" viewBox="0 0 810 500" '
        'role="img" aria-labelledby="title desc">',
        '<title id="title">TRAILBLAZER-ALZ 2 donanemab: side effects vs. efficacy</title>',
        '<desc id="desc">Comparison of donanemab and placebo adverse event rates per 100 patients '
        'alongside cognitive slowing, NNT vs. NNH, tau-PET null result, and whole-brain volume loss.</desc>',
        '<rect width="810" height="500" fill="white"/>',
        '<g font-family="sans-serif" fill="#162B3A">',
        # Header
        '<text x="36" y="38" font-size="22" font-weight="bold">'
        'Donanemab (TRAILBLAZER-ALZ 2): Benefit vs. Harm</text>',
        f'<text x="36" y="60" font-size="13.5" fill="#526673">'
        f'ClinicalTrials.gov posted results ({escape(result["trial"]["nct"])} · n = {n_total:,} · '
        f'76 weeks · {cc["passed"]}/{cc["total"]} checks)</text>',
        '<line x1="36" y1="74" x2="774" y2="74" stroke="#E2E7EA" stroke-width="1"/>',
        # Section heading & legend
        '<text x="36" y="98" font-size="12" font-weight="bold" letter-spacing="0.5" '
        'fill="#526673">ADVERSE EVENTS PER 100 PATIENTS</text>',
        '<rect x="466" y="88" width="12" height="10" rx="2" fill="#A5422B"/>',
        f'<text x="483" y="97" font-size="11.5" fill="#324754">Donanemab (n={n_safe_d})</text>',
        '<rect x="630" y="88" width="12" height="10" rx="2" fill="#95A5AE"/>',
        f'<text x="647" y="97" font-size="11.5" fill="#324754">Placebo (n={n_safe_p})</text>',
        # Right-side column labels
        '<text x="620" y="118" font-size="10.5" font-weight="bold" letter-spacing="0.4" '
        'fill="#637682">EXCESS</text>',
        '<text x="774" y="118" text-anchor="end" font-size="10.5" font-weight="bold" letter-spacing="0.4" '
        'fill="#637682">NNH</text>',
        '<line x1="608" y1="124" x2="608" y2="342" stroke="#E2E7EA" stroke-width="1"/>',
    ]

    # Vertical gridlines
    for tick in (0, 5, 10, 15, 20, 25):
        tx = x_pct(tick)
        col = "#93A4AC" if tick == 0 else "#ECEFF1"
        svg.append(f'<line x1="{tx:.1f}" y1="124" x2="{tx:.1f}" y2="342" stroke="{col}" stroke-width="1"/>')
        svg.append(f'<text x="{tx:.1f}" y="357" text-anchor="middle" font-size="11" fill="#637682">{tick}%</text>')

    # Paired horizontal bars
    for idx, (label, sublabel, h) in enumerate(rows):
        ry = 130 + idx * 43
        if idx > 0:
            svg.append(f'<line x1="36" y1="{ry - 8}" x2="774" y2="{ry - 8}" stroke="#F1F4F5" stroke-width="1"/>')
        p_drug = h["riskDrug"] * 100.0
        p_pbo = h["riskPlacebo"] * 100.0
        rd_pp = h["riskDifference"] * 100.0
        nnh = h["nnh"]

        w_drug = max(2.0, x_pct(p_drug) - x_left)
        w_pbo = max(2.0, x_pct(p_pbo) - x_left) if p_pbo > 0 else 2.0

        svg.extend([
            f'<text x="36" y="{ry + 11}" font-size="12.5" font-weight="bold">{escape(label)}</text>',
            f'<text x="36" y="{ry + 25}" font-size="10.5" fill="#637682">{escape(sublabel)}</text>',
            # Donanemab bar
            f'<rect x="{x_left:.1f}" y="{ry}" width="{w_drug:.1f}" height="12" rx="2" fill="#A5422B"/>',
            f'<text x="{x_left + w_drug + 6:.1f}" y="{ry + 10}" font-size="11.5" '
            f'font-weight="bold" fill="#A5422B">{p_drug:.1f}%</text>',
            # Placebo bar
            f'<rect x="{x_left:.1f}" y="{ry + 15}" width="{w_pbo:.1f}" height="10" rx="2" fill="#95A5AE"/>',
            f'<text x="{x_left + w_pbo + 6:.1f}" y="{ry + 24}" font-size="11" '
            f'fill="#526673">{p_pbo:.1f}%</text>',
            # Right stats
            f'<text x="620" y="{ry + 17}" font-size="12" fill="#324754">+{rd_pp:.1f} pp</text>',
            f'<text x="774" y="{ry + 17}" text-anchor="end" font-size="12.5" font-weight="bold" '
            f'fill="#162B3A">{nnh:.1f}</text>',
        ])

    svg.append(
        f'<text x="36" y="376" font-size="10.5" fill="#637682">'
        f'*Randomized population (n = {n_rand_d} / {n_rand_p}); other rows use safety population. '
        f'NNH = patients treated per 1 extra event.</text>'
    )

    # Bottom 4-card Efficacy & Biomarker strip
    iadrs_slow = hl["primaryIadrsRelativeSlowing"] * 100.0
    cdrsb_slow = hl["cdrsbRelativeSlowing"] * 100.0
    nnt_cdr = hl["nntCdrsbKraemerKupfer"]
    nnh_aria_e = hl["nnhAriaE"]
    lhh_e = hl["lhhAriaEVsCdrsb"]
    lhh_lo, lhh_hi = hl["lhhAriaEVsCdrsbCrudeRange"]
    nnh_serious = hl["nnhAriaESerious"]
    lhh_spans = result["likelihoodHelpedVsHarmed"]["aria_e_nonserious"]["lhhCrudeRangeSpansOne"]
    spans_note = "Spans 1" if lhh_spans else "Excludes 1"
    tau_diff = eps["tau_pet_suvr"]["diff"]
    tau_p = float(eps["tau_pet_suvr"]["p"])
    amyloid_diff = eps["amyloid_pet_centiloids"]["diff"]
    brain_diff = eps["whole_brain_volume_cm3"]["diff"]
    brain_lo, brain_hi = eps["whole_brain_volume_cm3"]["ci"]

    def m(val_str: str) -> str:
        return val_str.replace("-", "\u2212")

    cards = (
        (
            36, 176, "#EFF7F5", "#B8D7D1", "#0F606E",
            "COGNITIVE SLOWING",
            f"{iadrs_slow:.1f}% / {cdrsb_slow:.1f}%",
            "#162B3A",
            "iADRS (primary) / CDR-SB",
            "Modest slowing · p < 0.001",
        ),
        (
            224, 176, "#F4F7F8", "#D2DCE0", "#162B3A",
            "NNT VS. ARIA-E NNH",
            f"{nnt_cdr:.1f} vs. {nnh_aria_e:.1f}",
            "#162B3A",
            f"LHH {lhh_e:.2f} (crude {lhh_lo:.2f}–{lhh_hi:.2f})",
            f"{spans_note} · serious NNH {nnh_serious:.1f}",
        ),
        (
            412, 175, "#F6F7F8", "#D6DCE0", "#526673",
            "BRAIN PET SCANS",
            f"Tau Null (p={tau_p:.2f})",
            "#162B3A",
            f"Tau diff {m(f'{tau_diff:+.4f}')} SUVR",
            f"Amyloid cleared ({m(f'{amyloid_diff:.1f}')} CL)",
        ),
        (
            599, 175, "#FBF2ED", "#E4C5B6", "#A5422B",
            "BRAIN VOLUME LOSS",
            f"{m(f'{brain_diff:.2f}')} cm³",
            "#A5422B",
            "Extra whole-brain loss on drug",
            f"95% CI [{m(f'{brain_lo:.2f}')}, {m(f'{brain_hi:.2f}')}]",
        ),
    )

    cy, ch = 392, 92
    svg.append('<defs>')
    for i, (cx, cw, *_) in enumerate(cards):
        svg.append(f'<clipPath id="card-{i}"><rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="6"/></clipPath>')
    svg.append('</defs>')
    for i, (cx, cw, fill, stroke, accent, eyebrow, headline, h_col, line1, line2) in enumerate(cards):
        svg.extend([
            f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="6" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1"/>',
            f'<rect x="{cx}" y="{cy}" width="{cw}" height="4" fill="{accent}" clip-path="url(#card-{i})"/>',
            f'<text x="{cx + 12}" y="{cy + 23}" font-size="10" font-weight="bold" letter-spacing="0.4" '
            f'fill="{accent}">{escape(eyebrow)}</text>',
            f'<text x="{cx + 12}" y="{cy + 47}" font-size="16" font-weight="bold" '
            f'fill="{h_col}">{escape(headline)}</text>',
            f'<text x="{cx + 12}" y="{cy + 66}" font-size="10.5" fill="#324754">{escape(line1)}</text>',
            f'<text x="{cx + 12}" y="{cy + 81}" font-size="10.2" fill="#526673">{escape(line2)}</text>',
        ])

    svg.append('</g></svg>')
    path.write_text("\n".join(svg) + "\n", encoding="utf-8")
