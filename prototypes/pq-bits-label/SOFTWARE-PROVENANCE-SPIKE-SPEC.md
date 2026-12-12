# PQ-Bits software provenance evidence spike v0.2

## Decision

Build one deterministic vertical slice that turns a bounded Git comparison into
an inspectable evidence bundle. It must demonstrate feasibility without claiming
that line diffs prove design originality, fair credit, or legal ownership.

## Question tested

Can a local, offline tool preserve enough reproducible evidence about a baseline,
a candidate change, an optional held-out version, declared sources, dependency
manifests, and test outcomes to support later human review of inherited design,
new contribution, retained effect, degradation, or gain?

## Command

```sh
python3 pqbits_git_spike.py analyze \
  --repo /path/to/repository \
  --base BASE_REF \
  --target TARGET_REF \
  --heldout HELDOUT_REF \
  --claims claims.json \
  --test-command "python3 -m unittest" \
  --out evidence-output
```

The tool runs locally with the Python standard library and the installed `git`
command. It performs no network access and invokes the test command without a
shell.

## Evidence stages

| Stage | Spike evidence | Boundary |
|---|---|---|
| `declared_source` | Human-supplied source declarations and candidate boundary | A declaration is not proof |
| `admitted_provenance` | Locally resolvable Git commit and tree identifiers | Resolution proves existence in this repository, not historical causation |
| `observed_uptake` | Changed paths, content hashes, manifest changes, and test delta | A diff is not automatically a design contribution |
| `heldout_effect` | Target versus explicitly supplied held-out test result | Valid only within the supplied test scope |
| `retained_or_retired` | Conservative status derived from held-out evidence | No permanent credit or monetary entitlement is inferred |

## Mapping to PQ-Bits transformation terms

- `pre_transform_inheritance`: baseline commit/tree and available file evidence.
- `retained_post_transform_inheritance`: recorded as not quantitatively estimated
  unless a later method supplies direct evidence.
- `new_design_contribution`: preserved as a declared candidate boundary, never
  inferred from changed lines alone.
- `degradation_loss / synergy_gain`: represented only by an observed pass/fail
  delta in the declared test scope; no global value claim is made.

## Outputs

- `evidence.json`: canonical evidence record plus SHA-256 integrity digest.
- `report.md`: concise human-readable interpretation and limitations.
- reproducible fixture tests demonstrating base, target, and held-out behavior.

## Acceptance criteria

1. Resolve base, target, and optional held-out refs to full commit and tree IDs.
2. Record changed paths and SHA-256 content hashes without modifying the source
   repository.
3. Detect common dependency manifests and preserve their hashes.
4. Run one explicit test command in isolated archived snapshots.
5. Produce conservative stage statuses and an integrity digest.
6. Pass automated tests covering a known fixture in which target passes while
   base and held-out fail.
7. Make no authorship, originality, legal, security, or population-level claim.

## Explicit non-goals

- no generative-AI runtime or semantic similarity inference;
- no blockchain, token, payment, or automatic recognition allocation;
- no GitHub application, hosted service, or user interface;
- no universal dependency parser, SBOM generator, or standards-conformance claim;
- no automated decision that a contribution deserves credit.

## Next grant-funded layer

If the spike is reproducible, a funded phase can add Package URL and SPDX
interoperability, multiple repository/dependency cases, signed attestations,
review workflow, accessibility, packaging, and an upstream integration study.

