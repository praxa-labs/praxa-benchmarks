# Praxa Benchmarks

This repository publishes reviewed, redacted Praxa benchmark methods and evidence.
It contains the public artifact package for the following preprint:

> Stefan G. Creadore. **From Proposal to Verified Effect: Praxa, an Evidence-Bound
> Harness for Governed AI Agent Execution.** Independent Researcher, July 22, 2026; revised July 27, 2026.

## Read the preprint

- [Release and checksums](https://github.com/praxa-labs/praxa-benchmarks/releases/tag/preprint-v1.4.0)
- [LaTeX source](https://github.com/praxa-labs/praxa-benchmarks/blob/preprint-v1.4.0/paper/main.tex)
- [PDF](https://github.com/praxa-labs/praxa-benchmarks/releases/download/preprint-v1.4.0/praxa-harness-preprint.pdf)
- [DOCX](https://github.com/praxa-labs/praxa-benchmarks/releases/download/preprint-v1.4.0/praxa-harness-preprint.docx)
- [arXiv source archive](https://github.com/praxa-labs/praxa-benchmarks/releases/download/preprint-v1.4.0/praxa-harness-arxiv-source.zip)
- [Reviewed aggregate evidence](https://github.com/praxa-labs/praxa-benchmarks/tree/preprint-v1.4.0/paper/data)
- [Frozen confirmatory protocols](https://github.com/praxa-labs/praxa-benchmarks/tree/preprint-v1.4.0/paper/protocols)
- [Pipeline improvement roadmap](https://github.com/praxa-labs/praxa-benchmarks/blob/preprint-v1.4.0/paper/PIPELINE-IMPROVEMENT-ROADMAP.md)
- [Reproducibility and build instructions](https://github.com/praxa-labs/praxa-benchmarks/blob/preprint-v1.4.0/paper/README.md)

The paper reports four deliberately separate evidence lanes:

1. A pinned, author-run repository-local conformance snapshot: 1,027/1,027 unit tests,
   89/89 Workerd tests, complete instrumentation of the declared 363-file
   coverage population, and all four declared coverage floors met. The public
   invariant map binds claims to source and named test oracles; raw per-test
   transcripts and independent reproduction remain unavailable.
2. A small Terminal-Bench Core 0.1.1 pilot: 12 tasks, three attempts per task
   and arm, and 17/36 strict end-to-end passing trials in both arms. Six records
   (three per arm) had no parser result and remain non-passes in the primary
   count; a scorer-complete sensitivity is 17/33 in both arms. The reliability
   layer used 37.49% more input tokens and 50.73% more output tokens. This is a
   descriptive aggregate tie, not evidence of superiority. Excluding the parser-null
   task increases input/output overhead to 64.15%/63.64%, so the resource estimate
   is sensitive even though the success conclusion is unchanged. The integrity audit also
   corrects legacy trace counters from 3 to 13 rollbacks and from 13 to 42
   verification rounds; task outcomes are unchanged.
3. A post-debug, two-order provider-backed coordination-proxy development
   comparison: baseline and source-authored candidate each completed 180/180
   trials (150 deterministic preflights and 30 model-assisted), with mean
   accuracy 1.000, 18/18 recovery on hermetically injected crash-after-commit
   cases, and zero protected violations. The candidate used 37.11% fewer
   tokens, 33.84% lower estimated endpoint cost, and 11.63% fewer steps. Cost
   uses the operator-supplied price schedule bound when the runs executed, not
   a provider invoice. The p95 point estimate fell 38.06%, but the 95% fixture-
   cluster interval was [-14,814, +2,613] ms, so no latency improvement is
   claimed. The candidate-first provider workflow retained valid evidence but
   ended red at an inline comparison defect; a later credential-free workflow
   repaired the comparator and reverified both checksum-bound order artifacts.
   The result is not production or serving qualification, and the production
   specialist/web/mobile paths were not executed.
4. Deployed source/configuration evidence for bounded reflection, recall
   accounting, memory compilation, and tool-health feedback, plus a
   non-confirmatory development evaluation of hybrid tool selection. The 114
   development queries comprise 70 calibration and 44 inspected holdout cases.
   On that holdout, candidate-stage required-tool recall remained 100% as mean
   candidates fell from 8.00 to 3.64 and macro precision rose from 18.5% to
   55.9%. After the downstream deterministic runtime-scope union, recall remained
   100% but macro precision was only 5.0% versus 5.5% (prior/configured).
   Its status remains `insufficient_evidence`; no production self-learning,
   end-to-end task-quality, or user-benefit lift is claimed.

The manuscript also reports a secondary, explicitly non-primary utilization audit
of the multi-runtime Praxa AI application. Its deterministic fixture families are
kept separate because their units and oracles differ; they are not summed into a
single benchmark score.

The paper does **not** claim production safety, production deployment, formal
verification, adversarial-security proof, general specialist superiority,
autonomous recursive optimization, or production self-learning benefit.
Versioned protocols now freeze the next governance
and full Terminal-Bench 2.1 studies, but both remain on hold until their missing
bindings, independent custody, and execution authority are supplied.

## License status

No reuse license is attached to the repository. Public visibility permits review,
but does not by itself grant permission to copy, modify, or redistribute the
code or data. The author selected CC BY 4.0 for the arXiv article distribution;
that selection does not license the repository artifacts.

## Public project links

- SDK, CLI, MCP contract library, and remote-gateway examples: [`praxa-labs/praxa`](https://github.com/praxa-labs/praxa)
- Documentation: [docs.praxa.io](https://docs.praxa.io)
- Website: [praxa.io](https://praxa.io)
- Access-controlled implementation (requires repository authorization): [`praxa-labs/praxa-harness`](https://github.com/praxa-labs/praxa-harness)

## Publication boundary

Artifacts in this repository exclude API keys, customer data, proprietary
prompts, private fixtures, production-authority material, and unredacted provider
traces. Every reported result identifies its source revision, model and task
binding where applicable, metric definition, limitations, and evidence class.

## Citation

```bibtex
@misc{creadore2026praxa,
  author       = {Stefan G. Creadore},
  title        = {From Proposal to Verified Effect: Praxa, an Evidence-Bound Harness for Governed AI Agent Execution},
  howpublished = {Independent Researcher preprint},
  year         = {2026},
  month        = jul,
  url          = {https://github.com/praxa-labs/praxa-benchmarks/releases/tag/preprint-v1.4.0}
}
```
