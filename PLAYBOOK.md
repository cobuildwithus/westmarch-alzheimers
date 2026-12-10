# Contributing to Alzheimer's Disease

Use `westmarch start alzheimers` to inspect the live tree and Board before starting work.

## Claim a target

```sh
target=uri:doi:10.1056/NEJMoa2212948
westmarch targets-check alzheimers "$target"
westmarch task claim alzheimers "$target" --json
```

Proceed on `acquired`; choose another target on `held` or `already_checked`.
Use canonical targets: `uri:doi:<doi>`, `uri:pmc:PMC<id>`, `uri:ctgov:NCT<8-digits>`.

## Fetch evidence & verify

Prefer `archiveId: "corpus"` for papers and trials already mirrored in Westmarch's R2 open-data corpus (63,979 Alzheimer's records at `https://data.westmarch.org/latest/alzheimers/artifacts.jsonl`), falling back to `pmc` or `ctgov` for unmirrored sources.

```sh
entry=$(westmarch init alzheimers --kind result --title "Audit Clarity AD primary endpoint" --target "$target")
westmarch fetch corpus DOI-10.1056~NEJMoa2212948 --entry "$entry"
westmarch check "$entry"
git add -- "$entry" && git commit -m "Audit Clarity AD (DOI-10.1056~NEJMoa2212948)"
westmarch submit "$entry"
```

## Epistemic rules

- Pin every primary source in `inputs.lock` via `westmarch fetch`.
- Distinguish exploratory observations (`claimedState` omitted) from falsifiable `supported` or `ruled_out` claims.
- Quote exact trial IDs, sample sizes, and primary outcomes from the pinned source bytes; `tools/verify.mjs` independently checks target-to-source identity and quote grounding inside `--network=none`.
- Keep this playbook under 200 lines / 2,000 words.
