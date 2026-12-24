"""Compare ordinary stratified and token-signature grouped splits."""
import argparse
import random
import json
import sys
from collections import defaultdict, Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from support.model import Classifier, read_rows, tokenize, ROOT

def split_metrics(rows, grouped=False, seed=42):
    seen, ambiguous = {}, set()
    for text,label in rows:
        key=" ".join(text.lower().split())
        if key in seen and seen[key][1]!=label:
            ambiguous.add(key)
        seen[key]=(text,label)
    groups=defaultdict(lambda:defaultdict(list))
    for key,(text,label) in seen.items():
        if key in ambiguous:
            continue
        words=tokenize(text)
        signature=tuple(sorted(w for w in words if "_" not in w)) if grouped else key
        groups[label][signature].append((text,label))
    if grouped:
        label_by_signature=defaultdict(set)
        for label,keys in groups.items():
            for sig in keys:
                label_by_signature[sig].add(label)
        for label,keys in groups.items():
            for sig in list(keys):
                if len(label_by_signature[sig])>1:
                    del keys[sig]
    train,test=[],[]
    rng=random.Random(seed)
    for label,keys in sorted(groups.items()):
        buckets=list(keys.values())
        rng.shuffle(buckets)
        n=max(1,round(len(buckets)*.2)) if len(buckets)>1 else 0
        test.extend(row for bucket in buckets[:n] for row in bucket)
        train.extend(row for bucket in buckets[n:] for row in bucket)
    model=Classifier().fit(train)
    def metrics(items):
        matrix=defaultdict(Counter)
        for text,label in items:
            pred,_=model.predict(text)
            matrix[label][pred]+=1
        f=[]
        for label in groups:
            tp=matrix[label][label]
            actual=sum(matrix[label].values())
            pred=sum(x[label] for x in matrix.values())
            f.append(2*tp/(actual+pred) if actual+pred else 0)
        return {"rows":len(items),"accuracy":round(sum(matrix[k][k] for k in groups)/len(items),4),
                "macro_f1":round(sum(f)/len(f),4)}
    return {"train":metrics(train),"test":metrics(test)}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,default=ROOT/"data"/"bitext.csv")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    rows=read_rows(args.data)
    result={"random_stratified":split_metrics(rows),"token_signature_grouped":split_metrics(rows,True)}
    report=json.dumps(result,indent=2)
    print(report)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(report+"\n",encoding="utf-8")
