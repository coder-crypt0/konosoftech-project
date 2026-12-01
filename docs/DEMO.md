# Mentor review demo

Set up Gemini or start Ollama with the `qwen3:4b-instruct` model available. Run `.\run.ps1` and open [Speech Graph](http://127.0.0.1:8765). Prepare the full-speech run in advance. [Provider setup](README.md#run-from-source)

## Show why an edge exists

1. Choose **Paste / import transcript** and import [the short validation transcript](../data/validation_speech.txt). Select **Gemini API** and paste your key into the field, or use **Local LLM · Ollama**. Click **Generate graph**.
2. Open **Relations** and inspect an evidence button. Read the directed relationship label, its category, the exact words from the transcript and the model's explanation of how those words support the edge.
3. Inspect the **NASA** examples for a denial and a possibility. The text describes funding negatively and exploration of Venus as possible.
4. Generate the same input with **spaCy baseline**. Compare relation labels, the treatment of claim scope, and the additional dashed co-occurrence links.

## Show captions and provenance

1. Choose **Sample · YouTube captions** and generate with the selected LLM. Select a relationship and follow **Play** to inspect its timestamped evidence in the video.
2. Search `space science` and compare source passages returned by graph-assisted and keyword retrieval.
3. Export **JSON** or **CSV** and show that the relationship's explanation and caption times travel with the evidence.

## Questions to expect

**What changed after the first review?** The rules-based graph mostly linked terms that appeared together. The new pipeline runs contextual extraction, source checks and a separate model review before adding an explained semantic edge.

**What does validation establish?** The application checks the output shape, quotes and endpoint mentions. The model then judges whether the quote supports the relationship and its scope. A reviewer can use that quote to assess extraction errors or ambiguous captions.

**How will we measure quality?** Annotate entities and directed, labelled relationships in the same transcripts for both engines. Measure precision, recall, scope errors, quote correctness and runtime across several speeches.

**What happens when captions or the model are unavailable?** The app reports the failure. A pasted transcript can replace inaccessible captions. The spaCy baseline remains available as a separate method.
