# Industry project progress

## Mentor review implementation

| Shortcoming in the first prototype | Change applied | How to inspect it |
| --- | --- | --- |
| Captions went straight into grammar rules. Missing punctuation hurt relation coverage. | Feed overlapping excerpts to a local instruction model and preserve the original cue offsets. | Generate both graphs for the bundled caption track. |
| Named entities and noun phrases could miss contextual roles or misclassify names. | Ask the model for typed entities, require a source mention, and merge repeated labels across excerpts. | Open the Entities tab and select an entity to see its passages. |
| Shared sentence context dominated the graph. | Add directed, specific predicates and relation categories. Require both endpoint mentions and a verbatim quote. | Inspect the label and category in the Relations tab. |
| Edges had supporting sentences with little explanation of the link. | Review each grounded proposal in a separate model call and store its explanation alongside each quote. | Select an edge to view its explanation, source quote and cue times. |
| Rules offered limited interpretation of negation, modality and attribution. | Require polarity and modality in extraction and review them in context before adding an edge. | Import the validation transcript and inspect the denial and possibility. |
| Validity checks focused on output shape and provenance. | Check schema, endpoint mentions, evidence quotes and model review decisions before graph assembly. | Run the tests for fabricated evidence, reversed direction, duplicate mentions and failed model responses. |

Model review measures support within the transcript. Human-labelled entity and relation accuracy, caption-error tolerance and performance across other speeches remain open evaluation work.

### Verification

The 20 regression tests cover the legacy pipeline, source grounding, model review decisions, cue timestamps, overlapping excerpts and model error handling. The browser check exercised graph generation, evidence inspection, retrieval and CSV export with the spaCy baseline. It reproduced 55 entities, one parsed relation and 87 co-occurrence links on the bundled captions.

The LLM browser check used controlled model responses to verify labelled edges, negation, modality, explanations, caption times and CSV export. Ollama started locally. Network resets interrupted the model downloads, so live inference on the bundled speech remains unverified.

## Baseline review · 1 October 2026

The milestone count below describes the first prototype before the mentor review. **7 of its 10 milestones were implemented.**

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

### Observed baseline demo output

At the default 55-node setting, the automatic-caption demo contains 2,431 words. The first export produced 55 nodes, 88 links, 25 NLP sentence units, 1 parsed relation and 87 co-occurrence links. The initial cold indexing run took 2.63 seconds. These are one-run observations, not throughput benchmarks.

The low parsed-relation count is a significant limitation of this prototype on unpunctuated automatic captions. Named-entity errors are also visible: some astronomical objects are classified as persons, and caption recognition corrupts some names. The prototype preserves those outputs for review. It does not silently correct them or count co-occurrence links as verified facts.

A separate published **excerpt** of the same speech is provided for inspection with punctuation. It is shorter than the caption track, so differences in counts are illustrative and must not be interpreted as a controlled accuracy comparison. Its timestamps are null. A small synthetic fixture demonstrates the grammar rules separately and is clearly identified as a fixture.

### Original verification

Verification: 15 regression tests passed. Python dependency validation and JavaScript syntax checks passed. Real YouTube caption acquisition succeeded. One upstream Starlette deprecation warning is present in the test runner and does not affect the demo.

The 70% statement refers only to this explicitly scoped milestone list. No extraction accuracy percentage is claimed. The current deliverable demonstrates an implemented, repeatable workflow, source provenance, limitations and a concrete evaluation plan. Full GraphRAG and production readiness remain unfinished.
