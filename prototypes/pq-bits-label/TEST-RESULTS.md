# Verification — 11 December 2026

Verification was run locally with Python 3.12 and Git. Runtime code uses the
Python standard library; the software-provenance spike also invokes the local
`git` command.

## Results

- 29 automated tests passed: 26 retained label/record tests and 3 new Git-spike
  tests.
- All four bundled records passed the bounded `0.1` format and consistency
  checks, with zero warnings.
- Physical validation and authorship authentication remain explicitly
  `not_performed`.
- The software-spike fixture produced:
  - baseline test: failed;
  - candidate test: passed;
  - held-out removal test: failed;
  - held-out status: `supported_within_test_scope`;
  - repeated-run digest:
    `0144e35e8409fa6ab4524bf839af4692599490d754ad150ac2c3e588f707d794`.
- The automated test confirms that the source repository's HEAD and work-tree
  status are unchanged by the analysis.

## Commands

```sh
python3 -m unittest discover -s tests -v
python3 pqlabel.py validate \
  examples/training-cycle-1.json \
  examples/training-cycle-2.json \
  examples/training-cycle-2-revision.json \
  examples/plastics-literature-card.json
python3 make_git_spike_demo.py --out examples/software-spike --force
```

These checks demonstrate software behavior only. They do not validate physical
processes, establish historical causation or authorship, or determine fair
recognition or financial entitlement.
