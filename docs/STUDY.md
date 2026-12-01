# Applying Knowledge Graphs to Semantic Speech Analysis

Industry project technical note · PoC v0.2

## Mentor review update

The original caption graph contained 87 co-occurrence links and one grammatical relationship at the default 55-entity setting. Missing punctuation weakened the dependency parse, and co-occurrence gave reviewers little information about why two entities were connected. The workbench retains this pipeline as the spaCy baseline.

The local LLM path processes overlapping transcript excerpts with original source offsets. It extracts typed entities, specific directed predicates and exact quotes. The app requires an anchored mention for each entity and both endpoints in the supporting quote. A second call reviews the relation's direction, classification, polarity and modality against the excerpt, then explains the accepted link in one sentence. Both calls use structured JSON output. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs).

~~~mermaid
flowchart LR
    T[Transcript with caption cue offsets] --> C[Overlapping excerpts]
    C --> E[LLM entity and relationship extraction]
    E --> Q[Validate mentions and verbatim quotes]
    Q --> R[Review semantic support and explain]
    R --> G[Graph with source evidence and cue times]
~~~

The same model performs extraction and review in separate calls, so both passes can share interpretation errors. The grounding checks establish that the transcript contains the quote and endpoint mentions. Reviewers can use the displayed evidence to judge whether the explanation captures the speaker's meaning. The sections below document the first prototype and its design trade-offs.

## Problem and objective

Study the means and limitations of using knowledge graphs for semantic text analysis, then generate a graph from a YouTube speech. The practical objective is to make entities, relationships and supporting speech passages inspectable, rather than present an opaque generated summary.

The demonstration speech is John F. Kennedy's address at Rice University on 12 September 1962. The bundled source was obtained from the university's YouTube video; acquisition metadata records whether captions are automatic and retains cue timestamps. A published transcript fallback is available, and fallback output is explicitly labelled.

## What a knowledge graph represents

A knowledge graph describes entities connected by typed relationships. For example, `NASA — explores → space` describes a subject, predicate and object. A useful graph also records provenance: the source passage, its location, the extraction method, and any uncertainty.

RDF stores triples with globally identified resources and can support ontologies and formal reasoning. A property graph attaches attributes to nodes and edges and is convenient for traversal and evidence-rich exploration. This PoC uses an in-memory property graph; it does not implement RDF/OWL reasoning or claim that its noun-phrase graph is a curated factual knowledge base. [Neo4j's concept guide](https://graphrag.com/) provides the project’s starting reference.

## Means of construction and analysis

| Approach | Mechanism | Useful when | Principal limitation |
| --- | --- | --- | --- |
| Expert / ontology-led | Define vocabulary, entity types and allowed relations; curate triples | Accuracy, regulatory traceability, stable domain | Manual effort and schema maintenance |
| Rules and linguistic NLP | Named-entity recognition, noun phrases, dependency rules | Cheap, local, repeatable first prototype | Grammar coverage and language/domain errors |
| Neural relation extraction | Train or fine-tune models on labelled relations | Repeated domain tasks with evaluation data | Annotation cost and domain shift |
| LLM extraction | Prompt for entities, relation descriptions and structured output | Implicit relations and varied language | Fabrication, schema inconsistency, latency and cost |
| Co-occurrence graph | Connect entities sharing a text unit | Topic exploration and rough context retrieval | Association is not a semantic fact |
| Hybrid | Rules, model extraction, validation, entity linking and review | Practical production pipeline | More moving parts and careful evaluation |

spaCy provides named-entity recognition and syntactic dependencies. The implementation uses these features with explicit, limited rules. [spaCy linguistic features](https://spacy.io/usage/linguistic-features).

After construction, useful analyses include connected-entity exploration, paths, degree/mention counts, communities, evidence retrieval and graph-supported summarization. Graph density and centrality indicate representation structure, not factual importance or speaker intent.

## GraphRAG and how this prototype relates

Retrieval-augmented generation first retrieves relevant source material, then supplies it to a language model. GraphRAG adds graph structure to guide retrieval. The graph is a retrieval aid; it does not automatically make the final answer correct.

Microsoft's standard indexing pipeline extracts entities and relationships, detects communities, generates community reports and creates embeddings. Its FastGraphRAG alternative uses NLP noun phrases and text-unit co-occurrence for part of indexing, while still using a language model for community reports. Microsoft's documentation describes standard indexing as richer and more expensive, and the faster graph as noisier. [Indexing overview](https://microsoft.github.io/graphrag/index/overview/), [indexing methods](https://microsoft.github.io/graphrag/index/methods/).

The original research uses community summaries to support questions that require an overview of an entire corpus. This is broader than selecting a few similar chunks for a local question. [Edge et al., From Local to Global](https://arxiv.org/abs/2404.16130).

This prototype implements a subset: source ingestion, a graph index and graph-assisted **extractive** retrieval. It uses lexical entity seeds and one-hop graph expansion, then ranks original sentences. It includes neither semantic embeddings nor generative answers. Calling it a complete Microsoft GraphRAG implementation would be inaccurate.

## Baseline data flow

```mermaid
flowchart TD
    A[YouTube URL] --> B{English captions available?}
    B -->|Yes| C[Text and original cue timestamps]
    B -->|No| D[Visible error and transcript import]
    E[TXT / SRT / VTT] --> C
    C --> F[Normalize whitespace and retain source offsets]
    F --> G[Named entities and noun phrases]
    G --> H[Canonical labels and small alias map]
    H --> I[Rank entities and apply node limit]
    I --> J[Dependency relation candidates]
    I --> K[Explicit co-occurrence context links]
    J --> L[Graph edges with sentence evidence]
    K --> L
    L --> M[Communities and degree counts]
    M --> N[Inspect / retrieve / export]
```

Entity candidates are named persons, organizations, locations, objects/events and noun phrases. A small, transparent alias map merges America/United States and NASA/its expanded name. It is not a general entity-linking system. Numbers and dates are retained in evidence but are not promoted to graph nodes.

Dependency rules look for active subjects and direct/prepositional objects attached to verbs. Some coordinated and infinitival verbs inherit a subject. Simple grammatical negation and modal auxiliaries are recorded on the edge. Passive voice and pronouns remain unresolved. These rules do not capture all conditional, rhetorical or reported speech.

For contextual links, pairs sharing a sentence are connected. Only the first six retained entities and up to eight pairs per sentence are used, limiting growth. This bound biases the graph toward early mentions in long text units. Links carry `kind=cooccurrence` and are drawn dashed, without implying causal or factual relationships.

Communities use weighted greedy modularity on an undirected projection. Displayed parsed relations retain direction. Isolated nodes remain visible. Evidence timestamps cover contributing caption cues; they are not exact spoken-word alignment.

## Evidence model

```mermaid
erDiagram
    SOURCE ||--o{ SEGMENT : contains
    SEGMENT }o--o{ SENTENCE : contributes_to
    SENTENCE }o--o{ ENTITY : mentions
    ENTITY ||--o{ RELATION : source
    ENTITY ||--o{ RELATION : target
    RELATION }o--o{ SENTENCE : supported_by
    SOURCE {
        string title
        string origin
        string video_id
        boolean auto_generated
    }
    SEGMENT {
        string text
        float start
        float end
    }
    ENTITY {
        string id
        string label
        string type
        int mentions
    }
    RELATION {
        string relation
        string kind
        string polarity
        string modality
    }
```

## Retrieval flow

```mermaid
sequenceDiagram
    actor User
    participant UI as Workbench
    participant API as FastAPI
    participant Graph as Graph index
    User->>UI: Enter a topic or question
    UI->>API: Query and analysis ID
    API->>Graph: Match lemmatized terms to entity labels
    Graph-->>API: Seed entities and one-hop neighbors
    API->>API: Rank original sentences
    API-->>UI: Evidence and keyword baseline
    UI-->>User: Source passages and timestamp links
```

Graph score = keyword overlap + 3 × seed-entity matches + 0.5 × neighbor matches. The keyword baseline uses sentence-level word overlap. Neither score is a probability or a calibrated confidence measure. Neighbor sentences can provide useful context but can also reduce precision.

## Limitations and mitigations

| Limitation | Effect in speech analysis | Mitigation / next experiment |
| --- | --- | --- |
| Caption availability / blocking | URL ingestion can fail | Bundled demo and visible TXT/SRT/VTT import |
| ASR errors and missing punctuation | Wrong names, long sentences, weak dependency parsing | Compare manual/published transcript; retain original captions |
| Ambiguous entities | Rice may be food or a university; America may be geographic shorthand | Domain glossary, explicit entity linking and reviewer correction |
| Pronouns and passive voice | “We” is unresolved; relations can be missed | Coreference/passive extraction with evaluation |
| Negation, modality, conditionals | A candidate edge may misrepresent a promise or denial | Preserve source and simple markers; test broader scope handling |
| Co-occurrence noise | Shared text does not prove an action or causal link | Separate display/method flag; switch off context edges |
| Graph size and entity cap | Useful concepts may be dropped | Inspect candidate/omission counts; tune ranking; evaluate recall |
| Chunking choices | Long captions cause dense context and poor local evidence | Time-aware chunks or carefully evaluated punctuation restoration |
| Domain/language mismatch | Small English model misses specialist or Hindi–Punjabi terms | Language-specific models and domain-labelled examples |
| LLM-generated graph errors | More flexible extraction may invent facts | Evidence-constrained output, schema checks and human evaluation |
| Retrieval quality | Extra neighbors can be irrelevant | Compare against keyword/vector baselines using judged queries |
| Cost and latency | Full GraphRAG requires indexing and generation resources | Measure real corpus costs; cache indexes; choose scope deliberately |
| Privacy / permissions | A transcript can contain private speech or third-party content | Local processing, appropriate consent and retention policy |
| Prototype infrastructure | Memory cache has no durable history or access control | Add persistence/authentication before shared deployment |

## Evaluation plan and honest progress

The current regression tests validate parsing, input boundaries, edge provenance, basic negation/modality and extractive retrieval. These are functional checks, not an accuracy benchmark. The generated demo artifacts show actual model outputs, including errors and omissions. An untimed published excerpt is available as a second sample. Its shorter coverage means graph counts cannot be used as a controlled accuracy comparison.

For the next milestone, annotate a small set of 30–50 entities and 20–30 relationships from the speech. Compare automatic captions with the published transcript. Measure entity precision/recall, relation precision/recall, evidence correctness and timestamp overlap. Judge at least ten query results for relevance and compare precision@5/recall@5 against keyword and vector retrieval. Measure wall-clock indexing/query time and, if adding an LLM, token usage and cost. Do not report unsupported accuracy percentages.

## Proposed production extension

Start with a stable domain vocabulary, persistent evidence and reviewer corrections. Add optional ASR for videos without captions, then evaluate entity linking, coreference and schema-constrained LLM extraction. If evidence supports it, add embeddings and graph-guided retrieval, followed by answer generation with source citations. Add community reports only when corpus-wide questions warrant the indexing cost.

## References

1. [Neo4j GraphRAG Pattern Catalog](https://graphrag.com/).
2. [Microsoft GraphRAG indexing overview](https://microsoft.github.io/graphrag/index/overview/).
3. [Microsoft GraphRAG indexing methods](https://microsoft.github.io/graphrag/index/methods/).
4. [Edge et al. (2024), From Local to Global: A Graph RAG Approach to Query-Focused Summarization](https://arxiv.org/abs/2404.16130).
5. [spaCy linguistic features](https://spacy.io/usage/linguistic-features).
6. [youtube-transcript-api official repository](https://github.com/jdepoix/youtube-transcript-api).
7. [Rice University: John F. Kennedy speech](https://www.rice.edu/jfk-speech).
8. [Rice University speech video](https://www.youtube.com/watch?v=QXqlziZV63k).

Sources checked on 1 October 2026. PoC limitations and design trade-offs above are implementation observations and engineering analysis, not performance claims from these sources.
