# Industry project progress

Review build · 1 October 2026

The project has a working end-to-end PoC and a written study. The checklist below is a milestone count, not a measured estimate of engineering effort or accuracy. **7 of 10 planned milestones are implemented (70% by milestone count).**

| Milestone | State | Evidence |
| --- | --- | --- |
| Study construction methods and limitations | Implemented | `docs/STUDY.md`, browser report |
| Acquire a real speech transcript | Implemented | 361 real automatic YouTube caption cues in `data/kennedy_speech.json` |
| Extract entities and relation candidates | Implemented | spaCy pipeline and `data/demo_graph.json` |
| Preserve evidence and timestamps | Implemented | Evidence attached to every edge; video links from cue times |
| Interactive graph and export | Implemented | Workbench, JSON/CSV/Mermaid |
| Retrieve source passages through graph context | Implemented | Extractive search and keyword comparison |
| Document and functionally verify pipeline | Implemented | Architecture, evidence-model and sequence diagrams; regression tests |
| Human-labelled accuracy / retrieval benchmark | Pending | Need entity/relation annotations and judged questions |
| Audio transcription and multilingual support | Pending | Current input requires English captions or text |
| Evaluated full GraphRAG integration / shared deployment | Pending | Embeddings, generation, community reports, persistence/authentication |

## Observed demo output

At the default 55-node setting, the automatic-caption demo contains 2,431 words. The first export produced 55 nodes, 88 links, 25 NLP sentence units, 1 parsed relation and 87 co-occurrence links. The initial cold indexing run took 2.63 seconds. These are one-run observations, not throughput benchmarks.

The low parsed-relation count is a significant limitation of this prototype on unpunctuated automatic captions. Named-entity errors are also visible: some astronomical objects are classified as persons, and caption recognition corrupts some names. The prototype preserves those outputs for review. It does not silently correct them or count co-occurrence links as verified facts.

A separate published **excerpt** of the same speech is provided for inspection with punctuation. It is shorter than the caption track, so differences in counts are illustrative and must not be interpreted as a controlled accuracy comparison. Its timestamps are null. A small synthetic fixture demonstrates the grammar rules separately and is clearly identified as a fixture.

## Boundaries of the review claim

Verification: 15 regression tests passed. Python dependency validation and JavaScript syntax checks passed. Real YouTube caption acquisition succeeded. One upstream Starlette deprecation warning is present in the test runner and does not affect the demo.

The 70% statement refers only to this explicitly scoped milestone list. No extraction accuracy percentage is claimed. The current deliverable demonstrates an implemented, repeatable workflow, source provenance, limitations and a concrete evaluation plan. Full GraphRAG and production readiness remain unfinished.
