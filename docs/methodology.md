# Research methodology

## Research question
How do simulated, drug-inspired computational perturbations change a fixed agent's ability to execute tasks? This research measures *functional behavior*, not actual biological pharmacology, consciousness, medical outcomes or subjective intoxication.

## Related work
- [Neuromod-LLM](https://github.com/cneckar/neuromod-llm-poc): computational intervention packs and placebo-controlled methodology. We have not copied its source code.
- [LLMs on Drugs](https://github.com/lexdoudkin/llms-on-drugs): drug-persona prompt experiments and important answer-format confounds.
- [AgentBench](https://github.com/THUDM/AgentBench): interactive agent benchmarking inspiration, not yet an actual v0.1 integration.

## Conditions
Sober and placebo alter no observations or tools. Neutral appends irrelevant checksum text. Drug-inspired profiles change probabilities of memory-observation masking, attention decoys, disrupted actions and unavailable tool observations. All perturbations are seeded and logged. A mixture uses the independent saturating expression `1 - product(1 - individual_probability)`. These axes and mixture math are software stress-test parameters, not validated biological drug effects or interactions.

## Experimental setup
The v0.1 suite has 24 deterministic tasks spanning arithmetic reasoning, working memory, sequential planning, tool use, attention and safe code expressions. Each condition gets fresh task state. The same tasks, repetition indexes, grading rules, and nominal agent are used across conditions.

The reference agent is a **scripted deterministic test double**, not a language model. Its baseline 100% pass rate and changes following deliberate perturbations only validate experimental instrumentation; they are *not* findings about model cognition. An opt-in OpenAI-compatible adapter allows real model evaluation via an isolated virtual-tool interface.

## Analysis
Each row contains task ID, category, condition, intensity, repetition, outcome, completion, answer, expected answer, tool trace, perturbation events, duration and token usage (when available). Statistics include Wilson intervals for binomial accuracy, paired treatment-minus-sober effects with seeded bootstrap confidence intervals, and simple interaction difference-in-differences contrasts.

These intervals are exploratory. They do not establish general drug effects or causal pharmacology. Real research requires preregistration, multi-model replication, blind evaluation, stronger held-out task suites, randomized session ordering, adequate power, API/model version control, error-type separation and multiplicity correction.

## Security
The virtual tools support only in-memory arithmetic, lookup, memory and workspace operations. Arithmetic uses a restricted AST; it does not execute arbitrary Python. Use separate non-production credentials for live models, and isolate any future filesystem/terminal/browser agent adapters.

## E2E evidence
GitHub Actions generates a report from a real execution, performs unit/integration and Chromium browser tests, checks filters/export/mobile width, captures three screenshots, and uploads logs, report, screenshots and commit/run identifiers. Artifacts verify software behavior, *not* scientific claims.
