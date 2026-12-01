"""Local NLP extraction with inspectable evidence, rather than inferred facts."""
from bisect import bisect_left, bisect_right
from collections import Counter
from functools import lru_cache
from itertools import combinations
import re
import time

import networkx as nx
import spacy

ENTITY_TYPES = {"PERSON": "Person", "ORG": "Organization", "GPE": "Place", "LOC": "Place",
                "FAC": "Place", "PRODUCT": "Object", "EVENT": "Event", "WORK_OF_ART": "Object"}
BORING = {"thing", "way", "time", "year", "day", "people", "man", "part", "number", "kind",
          "reason", "world", "something", "anything", "one", "all", "history", "occasion",
          "today", "month", "week", "term", "minute", "half", "end", "course", "eye"}
ALIASES = {"united states of america": "United States", "america": "United States",
           "united states": "United States", "national aeronautics and space administration": "NASA",
           "nasa": "NASA"}


@lru_cache(maxsize=1)
def nlp():
    return spacy.load("en_core_web_sm", disable=["textcat"])


def canonical(text: str) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    text = re.sub(r"^(the|a|an|our|their|this|these|those|its|my|your)\s+", "", text, flags=re.I)
    text = re.sub(r"[’']s$", "", text)
    return ALIASES.get(text.casefold(), text)


def transcript_text(source: dict) -> tuple[str, list[tuple[int, int, int]]]:
    spans, pieces, offset = [], [], 0
    for index, segment in enumerate(source["segments"]):
        text = re.sub(r"\s+", " ", segment["text"]).strip()
        if not text:
            continue
        spans.append((offset, offset + len(text), index))
        pieces.append(text)
        offset += len(text) + 1
    full_text = " ".join(pieces)
    if not full_text:
        raise ValueError("Enter a non-empty transcript.")
    if len(full_text) > 50000:
        raise ValueError("The PoC supports transcripts up to 50,000 characters. Use a shorter excerpt.")
    return full_text, spans


def source_evidence(source, full_text, spans, start, end, sentence_id):
    first = bisect_right(spans, start, key=lambda span: span[1])
    last = bisect_left(spans, end, key=lambda span: span[0])
    matching = [segment for _, _, segment in spans[first:last]]
    segments = source["segments"]
    starts = [segments[index]["start"] for index in matching if segments[index].get("start") is not None]
    ends = [segments[index]["end"] for index in matching if segments[index].get("end") is not None]
    return {"sentence_id": sentence_id, "text": full_text[start:end].strip(),
            "start": min(starts, default=None), "end": max(ends, default=None), "segment_ids": matching}


def build_graph(source: dict, max_nodes: int = 55) -> dict:
    started = time.perf_counter()
    full_text, spans = transcript_text(source)
    doc = nlp()(full_text)
    candidates, occurrences, root_keys = {}, [], {}
    for entity in doc.ents:
        if entity.label_ not in ENTITY_TYPES:
            continue
        label = canonical(entity.text)
        if not label or len(label) > 70:
            continue
        key = label.casefold()
        candidates[key] = {"label": label, "type": ENTITY_TYPES[entity.label_]}
        occurrences.append((key, entity.start_char, entity.end_char, entity.root.i))
        root_keys[entity.root.i] = key
    for chunk in doc.noun_chunks:
        if chunk.root.i in root_keys or chunk.root.pos_ == "PRON" or chunk.root.lemma_.lower() in BORING:
            continue
        label = canonical(chunk.text)
        if len(label) < 3 or len(label) > 45 or len(label.split()) > 4 or not re.search(r"[a-zA-Z]", label):
            continue
        key = label.casefold()
        candidates.setdefault(key, {"label": label, "type": "Concept"})
        occurrences.append((key, chunk.start_char, chunk.end_char, chunk.root.i))
        root_keys[chunk.root.i] = key
    counts = Counter(item[0] for item in occurrences)
    ranked = sorted(candidates, key=lambda k: (candidates[k]["type"] != "Concept", counts[k], k), reverse=True)
    selected = set(ranked[:max_nodes])
    nodes = [{"id": key, **candidates[key], "mentions": counts[key]} for key in ranked[:max_nodes]]
    edges, sentences = {}, []

    def add_edge(left, right, relation, kind, evidence, polarity="positive", modality="asserted"):
        if left == right or left not in selected or right not in selected:
            return
        if kind == "cooccurrence":
            left, right = sorted([left, right])
        key = (left, right, relation, kind, polarity, modality)
        if key not in edges:
            edges[key] = {"source": left, "target": right, "relation": relation, "kind": kind,
                          "polarity": polarity, "modality": modality, "evidence": []}
        if evidence not in edges[key]["evidence"]:
            edges[key]["evidence"].append(evidence)

    for index, sentence in enumerate(doc.sents):
        present = list(dict.fromkeys(key for key, start, end, _ in occurrences
                                     if start >= sentence.start_char and end <= sentence.end_char and key in selected))
        evidence = source_evidence(source, full_text, spans, sentence.start_char, sentence.end_char, index)
        sentences.append({**evidence, "entities": present})
        for verb in sentence:
            if verb.pos_ != "VERB":
                continue
            subjects = [t for t in verb.children if t.dep_ in {"nsubj", "csubj"}]
            if not subjects and verb.dep_ in {"conj", "xcomp"}:
                subjects = [t for t in verb.head.children if t.dep_ == "nsubj"]
            objects = [(t, "") for t in verb.children if t.dep_ in {"dobj", "obj", "attr"}]
            for prep in verb.children:
                if prep.dep_ == "prep":
                    objects.extend((t, prep.lemma_) for t in prep.children if t.dep_ == "pobj")
            # Passive subjects and pronouns are deliberately left unresolved.
            polarity = "negative" if any(t.dep_ == "neg" for t in verb.children) else "positive"
            auxiliaries = [t.lemma_ for t in verb.children if t.dep_ == "aux"]
            modality = "modal" if any(t in {"will", "would", "may", "might", "can", "could", "should", "must"} for t in auxiliaries) else "asserted"
            if verb.dep_ in {"conj", "xcomp"}:
                if any(t.dep_ == "neg" for t in verb.head.children):
                    polarity = "negative"
                if any(t.dep_ == "aux" and t.lemma_ in {"will", "would", "may", "might", "can", "could", "should", "must"} for t in verb.head.children):
                    modality = "modal"
            for subject in subjects:
                for obj, preposition in objects:
                    left, right = root_keys.get(subject.i), root_keys.get(obj.i)
                    if left and right:
                        relation = verb.lemma_ + (f" {preposition}" if preposition else "")
                        add_edge(left, right, relation, "dependency", evidence, polarity, modality)
        # Restrict local context links to avoid quadratic graph growth. These are NOT facts.
        for left, right in list(combinations(present[:6], 2))[:8]:
            add_edge(left, right, "co-occurs with", "cooccurrence", evidence)

    return assemble_graph(source, full_text, nodes, edges.values(), sentences, len(candidates), started,
                          {"engine": "spaCy en_core_web_sm",
                           "relation_extraction": "dependency rules + sentence co-occurrence",
                           "max_nodes": max_nodes, "generative_model": False})


def assemble_graph(source, full_text, nodes, edges, sentences, candidate_count, started, method):
    result_edges = [{"id": f"e{index}", **edge, "weight": len(edge["evidence"])} for index, edge in enumerate(edges)]
    graph = nx.Graph()
    graph.add_nodes_from(n["id"] for n in nodes)
    for edge in result_edges:
        left, right = edge["source"], edge["target"]
        weight = graph.get_edge_data(left, right, {}).get("weight", 0) + edge["weight"]
        graph.add_edge(left, right, weight=weight)
    communities = list(nx.community.greedy_modularity_communities(graph, weight="weight")) if graph.number_of_edges() else [set([n]) for n in graph]
    group = {node: index for index, community in enumerate(communities) for node in community}
    for node in nodes:
        node.update(degree=graph.degree(node["id"]), community=group.get(node["id"], 0))
    return {"source": source, "nodes": nodes, "edges": result_edges, "sentences": sentences,
            "stats": {"nodes": len(nodes), "edges": len(result_edges), "sentences": len(sentences),
                      "words": len(full_text.split()), "communities": len(communities),
                      "dependency_relations": sum(e["kind"] == "dependency" for e in result_edges),
                      "cooccurrences": sum(e["kind"] == "cooccurrence" for e in result_edges),
                      "processing_seconds": round(time.perf_counter() - started, 3),
                      "candidate_entities": candidate_count, "omitted_entities": candidate_count - len(nodes)},
            "method": {**method, "retrieval": "lexical seed matching + one-hop graph expansion",
                       "timestamps": "caption cue bounds; absent for untimed transcripts"}}


def retrieve(graph: dict, query: str) -> dict:
    terms = {token.lemma_.casefold() for token in nlp()(query) if not token.is_stop and token.is_alpha}
    if not terms:
        return {"seeds": [], "expanded": [], "results": [], "baseline": [], "note": "Use a more specific topic or entity."}
    seeds = []
    for node in graph["nodes"]:
        node_terms = {token.lemma_.casefold() for token in nlp()(node["label"]) if not token.is_stop}
        if terms & node_terms:
            seeds.append(node["id"])
    neighbors = set(seeds)
    for edge in graph["edges"]:
        if edge["source"] in seeds or edge["target"] in seeds:
            neighbors.update([edge["source"], edge["target"]])
    scored, baseline = [], []
    for sentence in graph["sentences"]:
        words = set(re.findall(r"[a-z]+", sentence["text"].casefold()))
        lexical = len(terms & words)
        direct = len(set(seeds) & set(sentence["entities"]))
        expanded = len((neighbors - set(seeds)) & set(sentence["entities"]))
        if lexical:
            baseline.append({**sentence, "score": lexical})
        score = lexical + direct * 3 + expanded * 0.5
        if score:
            scored.append({**sentence, "score": score, "matched_entities": sorted(neighbors & set(sentence["entities"]))})
    return {"seeds": seeds, "expanded": sorted(neighbors - set(seeds)),
            "results": sorted(scored, key=lambda s: (-s["score"], s["sentence_id"]))[:6],
            "baseline": sorted(baseline, key=lambda s: (-s["score"], s["sentence_id"]))[:6],
            "note": ("Extractive evidence from transcript passages."
                     if graph.get("method", {}).get("generative_model")
                     else "Extractive evidence only. Graph context may include loosely related co-occurrences.")}
