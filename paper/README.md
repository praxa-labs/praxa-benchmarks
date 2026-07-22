# Preprint artifact and reproducibility guide

The canonical manuscript is [`main.tex`](main.tex). The PDF, DOCX, figures,
aggregate evidence, and arXiv source archive are derived publication artifacts.

## Evidence map

| Artifact | Purpose | Claim boundary |
|---|---|---|
| [`data/validation-summary.json`](data/validation-summary.json) | Pinned local regression evidence | Repository-local conformance only |
| [`data/terminal-bench-pilot.json`](data/terminal-bench-pilot.json) | Redacted aggregate provider-study results | Descriptive pilot; no superiority claim |
| [`data/recursive-harness-conformance.json`](data/recursive-harness-conformance.json) | Benchmark-gate protocol status | Synthetic mechanics only; provider run on hold |
| [`data/utilization-evidence.json`](data/utilization-evidence.json) | Secondary multi-runtime application audit | Dirty-tree source conformance; not primary publication evidence |
| [`figures/`](figures) | Deterministically generated plots and schematics | Quantitative plots derive from reviewed aggregates; architecture and evidence maps are labeled schematics |

Raw provider transcripts are intentionally excluded because the scientific claims
in this preprint require only the reviewed aggregates and cryptographic hashes.
The access-controlled source repository remains independent from this public
publication repository.

## Build

Prerequisites:

- Python 3.11 or newer with Matplotlib
- Tectonic 0.15 or newer (validated with Homebrew 0.15.0_5)
- Pandoc 3 or newer with citeproc
- `python-docx` for DOCX finishing and validation

From the repository root:

```bash
python3 paper/scripts/build_figures.py
python3 paper/scripts/validate_publication.py --source-only
python3 paper/scripts/build_publication.py
python3 paper/scripts/validate_publication.py
```

`build_publication.py` generates:

- `output/pdf/praxa-harness-preprint.pdf`
- `output/doc/praxa-harness-preprint.docx`
- `output/arxiv/praxa-harness-arxiv-source.zip`

The arXiv archive contains only the canonical LaTeX source, bibliography, and
publication figures. It is compiled again from the exact archive during
validation to detect missing or stale inputs.

## Reproduce the underlying measurements

The public package supports inspection and regeneration of the paper, figures,
and aggregate checks. Re-running the full implementation conformance suite needs
authorized access to source revision
`69cacd7f5c01cec311aec05efa8e66edc7a117ca`. Re-running the Terminal-Bench pilot
also requires the benchmark containers and the documented model provider. No
production credential or unredacted trace is included here.

## arXiv submission note

The package is submission-ready but has not been assigned an arXiv identifier.
After arXiv accepts a submission, add the identifier to `CITATION.cff`, the root
README, and the manuscript metadata in a new reviewed commit.
