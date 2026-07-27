# Preprint artifact and reproducibility guide

The canonical manuscript is [`main.tex`](main.tex). The PDF, DOCX, figures,
aggregate evidence, and arXiv source archive are derived publication artifacts.

## Evidence map

| Artifact | Purpose | Claim boundary |
|---|---|---|
| [`data/validation-summary.json`](data/validation-summary.json) | Pinned local regression evidence | Repository-local conformance only |
| [`data/invariant-test-map.json`](data/invariant-test-map.json) | Authority-to-effect invariant, source, test, and oracle mapping | Author-run file-level evidence; raw per-test transcripts and independent reproduction are unavailable |
| [`data/terminal-bench-pilot.json`](data/terminal-bench-pilot.json) | Redacted aggregate provider-study results | Descriptive pilot; no superiority claim |
| [`data/pilot-integrity-audit.json`](data/pilot-integrity-audit.json) | Outcome taxonomy, pass@k reconciliation, trace-counter correction, and source hashes | Read-only audit of archived artifacts; no provider rerun |
| [`data/recursive-harness-conformance.json`](data/recursive-harness-conformance.json) | Earlier deterministic benchmark-gate mechanics | Synthetic mechanics only; superseded as a provider-result artifact |
| [`data/provider-specialist-run-history.json`](data/provider-specialist-run-history.json) | Redacted provider-backed development history, coordination-proxy comparison, gate contract, and pricing inputs | Resource-efficiency finding at matched observed conformance; post-debug, non-confirmatory, benchmark-only |
| [`data/provider-specialist-counterbalanced-confirmation.json`](data/provider-specialist-counterbalanced-confirmation.json) | Two-order retained-artifact verification, workflow outcomes, checksum provenance, aggregate metrics, and qualification state | Stronger resource-efficiency development finding; candidate source-authored, non-confirmatory, and not production or serving qualification |
| [`data/learning-loop-tool-selection.json`](data/learning-loop-tool-selection.json) | Deployed learning-loop source/configuration parity and inspected staged hybrid tool-selection evaluation | Functionality, candidate-stage compression, and low runtime-union precision; no production self-learning or outcome lift |
| [`data/utilization-evidence.json`](data/utilization-evidence.json) | Secondary multi-runtime application audit | Dirty-tree source conformance; not primary publication evidence |
| [`protocols/`](protocols) | Frozen prospective governance and Terminal-Bench 2.1 methods | Protocol evidence only; activation and all confirmatory outcomes remain HOLD |
| [`schemas/`](schemas) | Trial-record, preregistration, signed database-lock, content-bound reconciliation, provider-history, and learning-loop evidence contracts | Exact supplied schedule/record reconciliation plus structural validation; artifact retrieval, custody, and signer trust remain separate |
| [`PIPELINE-IMPROVEMENT-ROADMAP.md`](PIPELINE-IMPROVEMENT-ROADMAP.md) | Falsifiable engineering and evaluation program for a competitive agentic pipeline | Prospective plan; no new benchmark result |
| [`arxiv-metadata.json`](arxiv-metadata.json) | Canonical arXiv title, author, categories, abstract, comments, license, and author-confirmation state | Submission metadata only; CC BY 4.0 and author attestations follow the author's most recent same-day arXiv submission precedent |
| [`figures/`](figures) | Deterministically generated plots and schematics | Quantitative plots derive from reviewed aggregates; architecture and evidence maps are labeled schematics |

Raw provider transcripts are intentionally excluded because they may contain
benchmark prompts, model completions, or operational details. This limits
independent trial-level audit: public readers can recompute values represented
in the reviewed aggregate and verify published hashes, but cannot reconstruct
each provider trajectory from this package. The confirmatory protocols require
content-addressed raw artifacts subject to license, privacy, and redaction
review. The access-controlled source repository remains independent from this
public publication repository.

No reuse license is currently attached to the repository. Public review is
available, but third-party reuse of repository artifacts requires an
author-selected repository license. The author selected CC BY 4.0 for the arXiv
article distribution; that selection does not license the repository artifacts.

## Build

Prerequisites:

- Python 3.12 (the release build records the exact interpreter and package versions)
- the exact Python dependency set in `requirements-publication.lock.txt`
- Tectonic 0.15 or newer (validated with 0.15.0)
- Pandoc 3 or newer with citeproc (validated with 3.10)
- LibreOffice for the independent DOCX-to-PDF visual inspection pass

Create an isolated environment with the locked dependency graph:

```bash
uv venv --python 3.12 .venv-publication
uv pip sync --python .venv-publication/bin/python paper/requirements-publication.lock.txt
```

From the repository root:

```bash
.venv-publication/bin/python paper/scripts/build_figures.py
.venv-publication/bin/python paper/scripts/validate_publication.py --source-only
.venv-publication/bin/python paper/scripts/build_publication.py
.venv-publication/bin/python paper/scripts/validate_publication.py
```

`build_publication.py` generates:

- `output/pdf/praxa-harness-preprint.pdf`
- `output/doc/praxa-harness-preprint.docx`
- `output/arxiv/praxa-harness-arxiv-source.zip`
- `output/publication-manifest.json`

The arXiv archive contains only the canonical LaTeX source, bibliography, and
publication figures. It is compiled again from the exact archive during
validation to detect missing or stale inputs. The publication manifest records
the Python, Matplotlib, python-docx, jsonschema, cryptography, Tectonic, Pandoc,
and figure-font identities used for the release build, and checksums the lock
file and build scripts. Figure/PDF metadata, DOCX core and ZIP timestamps, and
the arXiv ZIP timestamps use the fixed `2026-07-27T04:00:00Z` revision reproducibility
epoch, so repeated builds in the pinned environment are byte-identical.

## Reproduce the underlying measurements

The public package supports inspection and regeneration of the paper, figures,
and aggregate checks. Re-running the full implementation conformance suite needs
authorized access to source revision
`69cacd7f5c01cec311aec05efa8e66edc7a117ca`. Re-running the Terminal-Bench pilot
also requires the benchmark containers and the documented model provider. No
production credential or unredacted trace is included here. Re-running the
earlier provider-backed coordination-proxy comparison or hybrid tool-selection
evaluation requires access-controlled revision
`705abdce8c7dbeddca7988be8740d03977565fee`. Re-running the two-order
counterbalanced comparison requires access-controlled revision
`0ec152a41071347cff0f5d89d19c20f2c5409ec0`, its fixed fixtures, and the bound
provider/model environment.

## arXiv submission note

The package is build- and validation-ready but has not been assigned an arXiv identifier.
The primary category is `cs.AI`, with `cs.SE` requested as a cross-list. The
canonical portal metadata is [`arxiv-metadata.json`](arxiv-metadata.json); its
abstract is ASCII-only and limited to arXiv's 1,920-character maximum. Run
`validate_publication.py --submission-ready` before upload to require an
author-selected irrevocable distribution license and explicit identity,
affiliation, and submission-consent confirmations.
After arXiv accepts a submission, add the identifier to `CITATION.cff`, the root
README, and the manuscript metadata in a new reviewed commit.
