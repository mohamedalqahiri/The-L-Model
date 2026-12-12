# PQ-Bits Label 0.1 — bounded record format

This is an experimental, domain-specific format and validator. It is not a full implementation of JSON Schema, an EU Digital Product Passport, PROV-O, laboratory accreditation, or a chemical simulator.

## Layers and IDs

| Layer | Fields | Meaning |
|---|---|---|
| Identity | `identity.subject_id`, `record_id`, `revision` | A batch or documentation subject is distinct from a version of its record. Local URNs are identifiers, not resolving web links. |
| Design provenance | `provenance.design_sources` | Relations such as `derivesFrom`, `implements`, `inspiredBy` require their own evidence. A material input is not automatically design inheritance. |
| Physical lineage | `processing.accounting.inputs[].source_record/source_stream` | Explicit batch-to-batch, whole-stream transfers; distinct from design ancestry. |
| Processing | `protocol_id`, `protocol_version`, `event_id`, `conditions`, `metrics` | A reusable procedure, an individual event, and observations are distinct. |
| Evidence | `evidence` and claim `evidence_refs` | Publication, supplement, measurement file, declaration, or calculation fixture. The validator checks references exist; it does not read and verify their contents. |
| Review | `review.status`, `entries`, `limitations` | Disagreement and correction remain visible. Reviewer names and dates are declared, not authenticated. |
| Benefit | `provenance.realized_benefit` | Historical source records remain separate from realized benefits. No automatic monetary entitlement. |

Top-level fields are fixed in this version; nested extensions require documentation and are not all semantically validated. Use `template.json` for a complete starting object. Replace its IDs and obtain evidence appropriate to the intended record.

## Claims, unknowns, and uncertainty

Each condition/metric has `id`, `name`, `value`, `unit`, `status`, `evidence_refs`, `unknown_reason`, `uncertainty`.

- `unknown`: value must be null, with an explicit reason. A null is never zero.
- `declared`: an attributable statement, not established truth.
- `reported`: extracted from a source; not independently measured by this project.
- `computed`: output of a calculation; not physical validation.
- `measured`: can be recorded only in an `experimental_record`. This records a measurement claim, not its verification.

Known claims need explicit units and evidence IDs. Numeric inputs must be finite. Input JSON with duplicate keys or non-finite constants is rejected. Units on generic metrics are strings and are **not dimensionally checked or converted**. The specialized bookkeeping supports only g and kg and converts them for full-stream cross-record comparisons.

Uncertainty fields are qualitative strings in 0.1. Their presence is not a calibrated uncertainty model. Unknown or overlapping attribution estimates are valid; they are never summed or normalized. The denominator, method, evidence, overlap flag, uncertainty, and missingness explanation must accompany any reported fraction. A mass fraction is not a design, effort, or recognition share.

ACoD vector and transformation dimensions are storage placeholders. The program does not estimate, validate the substantive meaning of, or aggregate those scores. `C0` in examples means no calibrated confidence evaluation. The software does not calculate longitudinal/transitive recognition or choose beneficiaries.

## Bounded material bookkeeping

Only `basis: nonreacting_component_mass` is implemented. Use it when a justified scope treats named components as conserved (the bundled water/salt example is purely synthetic). A chemically changing polymer, reagent, or gas requires a properly defined element/stoichiometric balance and all relevant inputs; that is outside this MVP.

All streams in one record use `accounting.unit`. Explicitly enumerate relevant components; an absent key means the declarer states that component is absent. Use null when its amount is unknown. The software cannot detect unreported contaminants or omitted components.

For each conserved component:

`unexplained residual = total input − useful output − accounted unrecovered output`.

An unexplained residual is reported, not silently classified as physical loss or automatically corrected. It may reflect missing streams, measurement uncertainty, model error, or transcription/computation errors. This program does not infer the cause. If any relevant amount is null, a complete balance is unavailable; the corresponding summary is unknown.

The labels preserve the individual known quantities even when a summary is unknown. `tolerance` is a declared numerical tolerance, not a measured uncertainty bound.

Cross-record checks currently support full-stream transfers only; they check quantities when both sources are supplied. Missing referenced files produce an explicit unverified-history warning. Partial withdrawals, stock inventory, custody, double-allocation prevention, and global collection-to-product yields are not implemented. Revisions are record versions, not new physical processing events. No throughput or lifecycle claim is inferred from balance closure.

## Corrections and fingerprints

`revise` preserves the old input file and produces a new record with `supersedes`, predecessor digest, incremented revision, and a review note. It does not constitute independent review or a new physical run. The initial implementation creates review-only revisions; substantive corrections can be prepared in a separate new record but need validation and a documented change history.

Fingerprint: SHA-256 of UTF-8 JSON without `integrity`, using Python JSON serialization with sorted keys, compact separators, unescaped Unicode, and no non-finite values. Name: `pqlabel-json-v1`. This is a local canonicalization convention, **not** a claim of RFC 8785 compliance. Cross-language reproducibility needs a future canonicalization decision.

A hash detects difference against an available prior copy/digest. An editor can alter data and recompute the hash. There are no digital signatures, trusted timestamps, identity checks, external anchoring, or blockchain. The tool does not prove authorship, laboratory reality, source truth, legal permission, or a physically attached batch's identity.

The Markdown renderer is for the bundled trusted records and manual review, not an untrusted public upload service. A public UI would require sanitization, access controls, identity and storage decisions, and testing.

## Candidate interoperability mapping — documentation only

| PQ concept | Candidate PROV-O concept |
|---|---|
| Batch/version or design artifact | `prov:Entity` |
| Processing or design event | `prov:Activity` |
| Responsible person/organization/tool | `prov:Agent` (responsibility to be defined) |
| Material/design use and generation | `prov:used`, `prov:wasGeneratedBy` |
| Supported derivation | `prov:wasDerivedFrom`, potentially qualified derivation |
| Correction | `prov:wasRevisionOf` |

This is a design map; no RDF/JSON-LD export, ontology conformance tests, or standardized DPP mapping is implemented. PROV describes provenance relations, not fair credit weights. DPP product/material information is adjacent; this prototype does not claim regulatory conformity.

Primary references:

- W3C PROV-O, https://www.w3.org/TR/prov-o/
- European Commission, DPP for Repairers and Recyclers, https://single-market-economy.ec.europa.eu/single-market/digital-product-passport/repairers-and-recyclers_en
- Che et al. (2026), https://doi.org/10.1038/s41467-026-79649-5
