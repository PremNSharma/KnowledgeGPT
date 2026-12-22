"""Build a disposable corpus separate from the user's library."""
import argparse
import json
import math
import platform
import random
from pathlib import Path
from statistics import median
from uuid import uuid4

from catalog import Catalog

topics = ["travel claims", "equipment repair", "leave requests", "training grants",
          "vendor onboarding", "invoice review", "building access", "new hires",
          "customer returns", "contract renewal"]
cities = "Delhi Mumbai Pune Kolkata Jaipur Chennai Hyderabad Kochi Agra Indore".split()


def corpus():
    for i in range(1050):
        topic, city = topics[i % 10], cities[i // 10 % 10]
        code = f"KB-{10000 + i}"
        name = code + ".txt"
        body = (f"{code} | {city} | {topic}. The {city} team processes {topic} "
                f"within {1 + i % 17} working days. Route requests to desk {i // 100 + 1}.")
        yield name, body.encode(), f"How long do {topic} take in {city} under {code}?"


def run(offline):
    folder = Path("data/bench") / uuid4().hex[:8]
    print("Benchmark directory:", folder)
    if offline:
        db = Catalog(folder)
        split = lambda text: [text]
    else:
        from rag import Assistant
        assistant = Assistant(folder)
        db, split = assistant.db, assistant.split
    cases = list(corpus())
    for name, raw, _ in cases:
        db.add(name, raw, split)
    if not offline:
        assistant.rebuild()
    n = len(db.documents())
    assert n == len(cases)
    if offline:
        print(n, "synthetic files loaded. Checking SQLite only.")
        assert all(db.keyword(q)[0]["name"] == name for name, _, q in cases)
        print("All keyword lookups passed.")
        return
    assert assistant.index.count() == len(db.passages())
    assistant.search(cases[0][2])
    times, hits = [], 0
    for name, _, question in random.Random(42).sample(cases, 100):
        result = assistant.search(question)
        times.append(result["retrieval_ms"])
        hits += int(any(s["name"] == name for s in result["sources"]))
    report = dict(documents=n, chunks=assistant.index.count(), queries=len(times),
                  dataset="synthetic policies with reference codes", engine="MiniLM + Chroma",
                  system=platform.platform(), cpu=platform.processor(),
                  median_ms=median(times), p95_ms=sorted(times)[math.ceil(.95*len(times))-1],
                  max_ms=max(times), hit_at_3=hits/len(times))
    print(report)
    Path("benchmark-results.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    run(parser.parse_args().offline)
