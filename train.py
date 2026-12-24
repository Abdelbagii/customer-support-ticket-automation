"""Deterministic stratified holdout, deduplication, metrics, final corpus fit."""
import argparse
import json
import random
from collections import defaultdict, Counter
from pathlib import Path
from support.model import Classifier, read_rows, ROOT

def evaluate(rows, seed=42):
    seen = {}
    ambiguous = set()
    for text, label in rows:
        key = " ".join(text.lower().split())
        if key in seen and seen[key][1] != label:
            ambiguous.add(key)
        seen[key] = (text, label)
    groups = defaultdict(list)
    for key, row in seen.items():
        if key not in ambiguous:
            groups[row[1]].append(row)
    rng = random.Random(seed)
    train, test = [], []
    for label, group in sorted(groups.items()):
        rng.shuffle(group)
        n = max(1, round(len(group)*0.2)) if len(group) > 1 else 0
        train.extend(group[n:])
        test.extend(group[:n])
    if not test:
        raise ValueError("Not enough rows for holdout")
    classifier = Classifier().fit(train)
    matrix = defaultdict(Counter)
    for text, actual in test:
        prediction, _ = classifier.predict(text)
        matrix[actual][prediction] += 1
    scores = {}
    for label in sorted(groups):
        tp = matrix[label][label]
        predicted = sum(row[label] for row in matrix.values())
        actual = sum(matrix[label].values())
        precision = tp / predicted if predicted else 0
        recall = tp / actual if actual else 0
        f1 = 2*precision*recall/(precision+recall) if precision+recall else 0
        scores[label] = {"precision": round(precision,4), "recall": round(recall,4),
                         "f1": round(f1,4), "support": actual}
    report = {"train_rows": len(train), "test_rows": len(test),
              "accuracy": round(sum(matrix[k][k] for k in groups)/len(test),4),
              "macro_f1": round(sum(x["f1"] for x in scores.values())/len(scores),4),
              "per_category": scores, "confusion_matrix": dict(matrix)}
    return report, Classifier().fit(train + test)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=ROOT/"data"/"bitext.csv")
    args = parser.parse_args()
    report, model = evaluate(read_rows(args.data))
    report["dataset"] = args.data.name
    output = ROOT / "artifacts"
    output.mkdir(exist_ok=True)
    (output/"evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    model.save(output/"model.json")
    print(json.dumps(report, indent=2))
