# Progress review script

## Opening (20 seconds)

“We are studying how a knowledge graph can make speech transcripts searchable by entities and relationships. The current prototype fetches captions from a real YouTube speech, creates a graph, and links each connection to the original passage.”

## Demonstration (2–3 minutes)

1. Open `http://127.0.0.1:8765` and generate the Kennedy speech graph.
2. Point out entity types, mention counts, dashed context links and solid parsed relations. The automatic captions lack punctuation, which limits relation extraction.
3. Select **Entities**, choose **Houston**, and inspect its source sentences. Follow **Play** to the relevant caption time.
4. Enter **space science** in Search the speech. Compare graph-expanded evidence with keyword matches. Extra context is visible, not automatically assumed better.
5. Choose **Sample · published excerpt** and generate it to inspect a punctuated excerpt. Explain that it is shorter and untimed, so the counts are not an accuracy comparison. Alternatively import `data/validation_speech.txt`, a synthetic fixture, to demonstrate negation and modality.
6. Export JSON, CSV or Mermaid. Open the study page and explain the pipeline diagram.

## Questions to expect

**Is this GraphRAG?** It demonstrates graph indexing and extractive graph-guided retrieval. Full Microsoft GraphRAG adds embeddings, language-model generation and community reports; those are future evaluation work.

**Why use a graph?** It makes entity connections and their evidence visible and allows neighbor-based retrieval. This can connect related passages, but can also introduce noise.

**Are these edges verified facts?** No. Parsed relations are grammatical extraction candidates, and co-occurrence links are associations. The original sentence must be reviewed.

**Why are there few solid links in automatic captions?** Missing punctuation and inaccurate capitalization make sentence/dependency analysis less reliable. The output exposes this limitation rather than hiding it.

**How do you measure quality?** Build a human-labelled set for entity and relation precision/recall, judge retrieval relevance, and compare automatic captions with a corrected transcript. Functional tests already check the implemented pipeline; accuracy has not been measured.

**What happens when YouTube fails?** The app shows an error and allows transcript import; the bundled demo remains available.

**What remains?** Accuracy evaluation, optional audio transcription, stronger entity linking/coreference, and evaluated LLM/vector retrieval. Authentication and persistence are required for shared deployment.
