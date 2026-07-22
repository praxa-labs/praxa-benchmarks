# Praxa Benchmarks

This repository publishes reviewed, redacted Praxa benchmark methods and evidence.
It contains the public artifact package for the following preprint:

> Stefan Creadore. **From Proposal to Proof: Praxa, an Evidence-Bound Harness for
> Governed AI Agent Utilization.** Praxa Labs, July 22, 2026.

## Read the preprint

- [LaTeX source](paper/main.tex)
- [PDF](output/pdf/praxa-harness-preprint.pdf)
- [DOCX](output/doc/praxa-harness-preprint.docx)
- [arXiv source archive](output/arxiv/praxa-harness-arxiv-source.zip)
- [Reviewed aggregate evidence](paper/data)
- [Reproducibility and build instructions](paper/README.md)

The paper reports two deliberately separate evidence lanes:

1. A pinned, repository-local conformance snapshot: 1,027/1,027 unit tests,
   89/89 Workerd tests, complete instrumentation of the declared 363-file
   coverage population, and all four declared coverage floors met.
2. A small Terminal-Bench Core 0.1.1 pilot: 12 tasks, three attempts per task
   and arm, and 17/36 passing trials in both arms. The reliability layer used
   37.49% more input tokens and 50.73% more output tokens. This is a null
   aggregate result, not evidence of superiority.

The manuscript also reports a secondary, explicitly non-primary utilization audit
of the multi-runtime Praxa AI application. Its deterministic fixture families are
kept separate because their units and oracles differ; they are not summed into a
single benchmark score.

The paper does **not** claim production safety, production deployment, formal
verification, live-provider superiority, or general model-quality improvement.
Protected provider benchmarking and production graduation remain on hold until
fresh evidence is independently reviewable.

## Public project links

- SDK, CLI, and MCP server: [`praxa-labs/praxa`](https://github.com/praxa-labs/praxa)
- Documentation: [docs.praxa.io](https://docs.praxa.io)
- Website: [praxa.io](https://praxa.io)
- Access-controlled implementation: [`praxa-labs/praxa-harness`](https://github.com/praxa-labs/praxa-harness)

## Publication boundary

Artifacts in this repository exclude API keys, customer data, proprietary
prompts, private fixtures, production-authority material, and unredacted provider
traces. Every reported result identifies its source revision, model and task
binding where applicable, metric definition, limitations, and evidence class.

## Citation

```bibtex
@misc{creadore2026praxa,
  author       = {Stefan Creadore},
  title        = {From Proposal to Proof: Praxa, an Evidence-Bound Harness for Governed AI Agent Utilization},
  howpublished = {Praxa Labs preprint},
  year         = {2026},
  month        = jul,
  url          = {https://github.com/praxa-labs/praxa-benchmarks}
}
```
