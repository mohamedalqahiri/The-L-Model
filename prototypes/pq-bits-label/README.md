# PQ-Bits Label

PQ-Bits Label is an offline, evidence-aware prototype for preserving design
provenance, material/process records, uncertainty, and review history without
collapsing them into an automatic credit or payment score.

Release candidate **0.1.1** adds a deterministic software-provenance spike. It
can compare bounded Git snapshots, hash changed file contents and dependency
manifests, resolve declared local sources, and run one caller-supplied test in
archived snapshots. A held-out result is reported only within that test scope.

## Verified in this release

- 29 automated tests pass.
- The bundled records pass format and consistency validation.
- The synthetic Git demo is reproducible: a failing baseline, passing candidate,
  and failing held-out removal produce the same evidence digest on repeated runs.
- The source repository is not checked out or modified by test execution.

These are software-behavior results. They do not prove authorship, design
originality, legal ownership, material composition, laboratory performance,
energy savings, fair credit, or financial entitlement.

## Quick start

Requires Python 3.10+ and, for the software spike, Git.

```sh
python3 -m unittest discover -s tests -v
python3 pqlabel.py validate \
  examples/training-cycle-1.json \
  examples/training-cycle-2.json \
  examples/training-cycle-2-revision.json \
  examples/plastics-literature-card.json
python3 make_git_spike_demo.py --out my-spike-demo
```

To inspect another local repository:

```sh
python3 pqbits_git_spike.py analyze \
  --repo /path/to/repository \
  --base BASE_REF \
  --target TARGET_REF \
  --heldout HELDOUT_REF \
  --claims claims.json \
  --test-command "python3 -m unittest" \
  --allow-test-execution \
  --out evidence-output
```

Test commands are never executed without the explicit
`--allow-test-execution` flag. They run without a shell in temporary archives of
the requested commits. Review repository code before opting in.

For the full description, see [README-AR.md](README-AR.md),
[FORMAT.md](FORMAT.md), and
[SOFTWARE-PROVENANCE-SPIKE-SPEC.md](SOFTWARE-PROVENANCE-SPIKE-SPEC.md).

## License and attribution

- code, tests, and machine-readable templates: Apache-2.0;
- documentation and human-readable labels: CC BY 4.0;
- synthetic/generated demo data: CC0 1.0;
- the literature-extraction card: CC BY 4.0 for this project's original
  selection, arrangement, and annotations; third-party publication rights are
  unaffected.

See [REUSE.toml](REUSE.toml), [NOTICE](NOTICE),
[LICENSE-MIGRATION.md](LICENSE-MIGRATION.md), and
[AI-ASSISTANCE.md](AI-ASSISTANCE.md). The original L/PQ-Bits framework is by
Mohamed Al-Qahiri. Implementation assistance by ChatGPT/Codex is disclosed and
requires human review.
