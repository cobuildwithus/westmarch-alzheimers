// Deterministic evidence stage for the Clarity AD (lecanemab) audit.
// Reads the checker job from stdin, decodes the pinned corpus record
// (inputs[0]), confirms its digest, and emits the verbatim abstract
// quotes that carry the primary endpoint, amyloid PET, and ARIA-E figures.
// Exits non-zero if the bytes or any quote fail to match.
import { createHash } from "node:crypto"

const EXPECTED_ID = "DOI-10.1056~NEJMoa2212948"

const QUOTES = [
  // Primary end point: CDR-SB change at 18 months.
  "The adjusted least-squares mean change from baseline at 18 months was 1.21 with lecanemab and 1.66 with placebo (difference, -0.45; 95% confidence interval [CI], -0.67 to -0.23; P<0.001)",
  // Key secondary end point: amyloid PET (698-participant substudy).
  "there were greater reductions in brain amyloid burden with lecanemab than with placebo (difference, -59.1 centiloids; 95% CI, -62.6 to -55.6)",
  // Safety: infusion reactions and ARIA-E in the lecanemab arm.
  "Lecanemab resulted in infusion-related reactions in 26.4% of the participants and amyloid-related imaging abnormalities with edema or effusions in 12.6%",
]

function fail(message) {
  process.stderr.write(message + "\n")
  process.exit(1)
}

const chunks = []
for await (const chunk of process.stdin) chunks.push(chunk)
const job = JSON.parse(Buffer.concat(chunks).toString("utf8"))

const input = job.inputs?.[0]
if (!input?.bytesBase64 || !input?.lock?.sha256) fail("Missing inputs[0]")

const bytes = Buffer.from(input.bytesBase64, "base64")
const digest = createHash("sha256").update(bytes).digest("hex")
if (digest !== input.lock.sha256) fail(`Digest mismatch: ${digest} != ${input.lock.sha256}`)

const record = JSON.parse(bytes.toString("utf8"))
if (record.universalId !== EXPECTED_ID) fail(`Unexpected record ${record.universalId}`)

const abstract = String(record.abstract ?? "")
const missing = QUOTES.filter((q) => !abstract.includes(q))
if (missing.length) fail(`Quotes not found in abstract: ${JSON.stringify(missing)}`)

process.stdout.write(JSON.stringify({ quotes: QUOTES }) + "\n")
