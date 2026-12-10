import { createHash } from "node:crypto"

const hash = (bytes) => createHash("sha256").update(bytes).digest("hex")

function normalize(s) {
  return String(s ?? "").trim().toLowerCase()
}

function targetMatchesPayload(target, rawText) {
  const doiMatch = /^uri:doi:(.+)$/i.exec(target)
  const pmcMatch = /^uri:pmc:(PMC[1-9]\d*)$/i.exec(target)
  const nctMatch = /^uri:ctgov:(NCT\d{8})$/i.exec(target)
  let parsed = null
  try {
    parsed = JSON.parse(rawText)
  } catch {
    parsed = null
  }
  if (doiMatch) {
    const doi = normalize(doiMatch[1])
    const tildeDoi = "doi-" + doi.replaceAll("/", "~")
    if (parsed && typeof parsed === "object") {
      const ids = [
        parsed.universalId,
        parsed.universal_id,
        parsed.displayId,
        parsed.doi,
        parsed.external_ref,
        parsed.externalRef,
      ].map(normalize)
      return ids.some((id) => id === doi || id === tildeDoi || id.endsWith(":" + doi))
    }
    return normalize(rawText).includes(doi)
  }
  if (pmcMatch) {
    const pmc = normalize(pmcMatch[1])
    if (parsed && typeof parsed === "object") {
      const ids = [parsed.universalId, parsed.universal_id, parsed.displayId, parsed.external_ref].map(normalize)
      return ids.includes(pmc)
    }
    return normalize(rawText).includes(pmc)
  }
  if (nctMatch) {
    const nct = normalize(nctMatch[1])
    if (parsed && typeof parsed === "object") {
      const ids = [
        parsed.universalId,
        parsed.universal_id,
        parsed.displayId,
        parsed.external_ref,
        parsed?.protocolSection?.identificationModule?.nctId,
      ].map(normalize)
      return ids.includes(nct)
    }
    return normalize(rawText).includes(nct)
  }
  return false
}

function quotesGrounded(evidence, rawText) {
  if (!evidence || !Array.isArray(evidence.quotes)) return true
  const hay = rawText.replace(/\s+/g, " ").toLowerCase()
  return evidence.quotes.every(
    (q) => typeof q === "string" && q.trim().length >= 8 && hay.includes(q.replace(/\s+/g, " ").trim().toLowerCase())
  )
}

const chunks = []
for await (const chunk of process.stdin) chunks.push(chunk)
const { entry, inputs, controls, evidence } = JSON.parse(Buffer.concat(chunks).toString("utf8"))
const [target] = entry.targets ?? []

const controlsOk =
  Array.isArray(controls) &&
  controls.length > 0 &&
  controls.every((c) => targetMatchesPayload(c.target, JSON.stringify(c.response)) === c.expected)

let passed = false
let digestSummary = null
if (controlsOk && entry.kind === "result" && entry.targets?.length === 1 && inputs.length >= 1) {
  const matched = []
  let allValid = true
  for (const { lock, bytesBase64 } of inputs) {
    const bytes = Buffer.from(bytesBase64, "base64")
    if (hash(bytes) !== lock.sha256) {
      allValid = false
      break
    }
    const text = bytes.toString("utf8")
    if (targetMatchesPayload(target, text) && quotesGrounded(evidence, text)) {
      matched.push({ canonicalId: lock.canonicalId, sha256: lock.sha256, bytes: bytes.length })
    }
  }
  if (allValid && matched.length >= 1) {
    passed = true
    digestSummary = {
      target,
      matched,
      quoteCount: Array.isArray(evidence?.quotes) ? evidence.quotes.length : 0,
    }
  }
}

const artifactBytes = passed && digestSummary ? Buffer.from(JSON.stringify(digestSummary)) : null
console.log(
  JSON.stringify({
    outcome: passed ? "pass" : "fail",
    verifyMode: "certificate",
    measuredChecked: passed ? 1 : 0,
    ...(artifactBytes && {
      artifactSha256: hash(artifactBytes),
      artifactBase64: artifactBytes.toString("base64"),
    }),
    target: passed ? target : undefined,
    runtime: { node: process.version },
    summary: passed
      ? `Verified ${target} against ${digestSummary.matched.length} pinned source blob(s) (${digestSummary.quoteCount} verbatim quotes grounded).`
      : `Pinned source bytes failed target identity or verbatim quote verification for ${target ?? "unknown target"}.`,
  })
)
