"""Produce a checked-in graph snapshot for inspection without running the UI."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.graph import build_graph, retrieve
from app.transcripts import demo_source

graph = build_graph(demo_source())
(ROOT / "data" / "demo_graph.json").write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")
labels = {node["id"]: node["label"] for node in graph["nodes"]}
with (ROOT / "data" / "demo_relations.csv").open("w", encoding="utf-8", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(["source", "relation", "target", "kind", "polarity", "modality", "sentence", "start", "end"])
    for edge in graph["edges"]:
        for evidence in edge["evidence"]:
            writer.writerow([labels[edge["source"]], edge["relation"], labels[edge["target"]], edge["kind"],
                             edge["polarity"], edge["modality"], evidence["text"], evidence["start"], evidence["end"]])
result = retrieve(graph, "space science")
(ROOT / "data" / "demo_retrieval.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(graph["stats"], indent=2))
