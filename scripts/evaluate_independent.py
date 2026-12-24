"""Evaluate frozen model on original, independently authored synthetic examples."""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from support.model import Classifier, ROOT, read_rows

ALIASES = {"CANCELLATION_FEE":"CANCEL","NEWSLETTER":"SUBSCRIPTION","SHIPPING_ADDRESS":"SHIPPING"}

def canonical(label):
    return ALIASES.get(label, label)

def evaluate(model, rows, source_rows=()):
    normalized = {" ".join(t.lower().split()) for t, _ in source_rows}
    overlap = sum(" ".join(t.lower().split()) in normalized for t, _ in rows)
    matrix = defaultdict(Counter)
    high_total = high_correct = 0
    errors = []
    for text, actual in rows:
        prediction, score = model.predict(text)
        actual, prediction = canonical(actual), canonical(prediction)
        matrix[actual][prediction] += 1
        if score >= .55:
            high_total += 1
            high_correct += prediction == actual
        if prediction != actual:
            errors.append({"text":text,"expected":actual,"predicted":prediction,"score":score})
    scores = {}
    for label, counts in sorted(matrix.items()):
        tp = counts[label]
        predicted = sum(c[label] for c in matrix.values())
        support = sum(counts.values())
        p = tp/predicted if predicted else 0
        r = tp/support if support else 0
        scores[label] = {"precision": round(p,4), "recall": round(r,4),
                         "f1": round(2*p*r/(p+r),4) if p+r else 0, "support":support}
    return {"examples":len(rows),"exact_normalized_overlap":overlap if source_rows else None,
            "accuracy":round(sum(c[k] for k,c in matrix.items())/len(rows),4),
            "macro_f1":round(sum(c["f1"] for c in scores.values())/len(scores),4),
            "high_confidence_coverage":round(high_total/len(rows),4),
            "high_confidence_accuracy":round(high_correct/high_total,4) if high_total else None,
            "per_category":scores,"confusion_matrix":dict(matrix),"errors":errors}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=ROOT/"artifacts"/"model.json")
    parser.add_argument("--data", type=Path, default=ROOT/"data"/"independent_test.csv")
    parser.add_argument("--source-data", type=Path, default=ROOT/"data"/"bitext.csv")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(Classifier.load(args.model), read_rows(args.data),
                      read_rows(args.source_data) if args.source_data.exists() else [])
    rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered+"\n", encoding="utf-8")
    print(rendered)
