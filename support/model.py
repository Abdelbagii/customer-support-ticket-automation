"""Dependency-free multinomial Naive Bayes with Laplace smoothing."""
import csv
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def tokenize(text):
    text = re.sub(r"\{\{.*?\}\}", " ", text.lower())
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b", " ", text)
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", text)
    return words + ["_".join(pair) for pair in zip(words, words[1:])]

def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = []
        for row in csv.DictReader(file):
            text, label = row.get("instruction", "").strip(), row.get("category", "").strip().upper()
            if text and label:
                rows.append((text, label))
        return rows

class Classifier:
    def __init__(self):
        self.docs = Counter()
        self.counts = defaultdict(Counter)
        self.vocab = set()
        self.totals = {}

    def fit(self, rows):
        self.docs.clear()
        self.counts.clear()
        self.vocab.clear()
        for text, label in rows:
            self.docs[label] += 1
            tokens = tokenize(text)
            self.counts[label].update(tokens)
            self.vocab.update(tokens)
        if len(self.docs) < 2 or not self.vocab:
            raise ValueError("Training requires at least two categories and usable text")
        self.totals = {label: sum(c.values()) for label, c in self.counts.items()}
        return self

    def predict(self, text):
        words = Counter(w for w in tokenize(text) if w in self.vocab)
        if not words:
            return "UNKNOWN", 0.0
        scores = {}
        for label, count in self.docs.items():
            wc = self.counts[label]
            denominator = self.totals[label] + len(self.vocab)
            scores[label] = math.log(count / sum(self.docs.values())) + sum(
                n * math.log((wc[w] + 1) / denominator) for w, n in words.items())
        best = max(scores, key=scores.get)
        probability = 1 / sum(math.exp(v - scores[best]) for v in scores.values())
        return best, round(probability, 4)

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"docs": self.docs, "counts": self.counts}), encoding="utf-8")

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        model = cls()
        model.docs.update(data["docs"])
        for label, words in data["counts"].items():
            model.counts[label].update(words)
            model.vocab.update(words)
        model.totals = {label: sum(c.values()) for label, c in model.counts.items()}
        return model

def get_model():
    path = ROOT / "artifacts" / "model.json"
    if path.exists():
        report = path.with_name("evaluation.json")
        source = json.loads(report.read_text(encoding="utf-8")).get("dataset", "custom") if report.exists() else "custom"
        return Classifier.load(path), f"trained model ({source})"
    return Classifier().fit(read_rows(ROOT / "data" / "demo.csv")), "synthetic demo model"
