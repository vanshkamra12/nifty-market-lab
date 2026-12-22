"""Verify published synthetic artifacts and independently recompute row metrics.

Standard library only; never trains, regenerates data or reads private sources.
"""
from collections import defaultdict
import csv
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXP=ROOT/'experiments/stream-risk-v1'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_file(relative, expected, base=ROOT):
    path=base/relative
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or not path.is_file() or digest(path)!=expected:
        raise ValueError(f'artifact hash/path mismatch: {relative}')


def average_precision(records):
    positives=sum(y for y,p in records)
    if not positives:return None
    true_positive=total=0
    result=0.0
    ordered=sorted(records,key=lambda pair:pair[1],reverse=True)
    for score, group in itertools.groupby(ordered,key=lambda pair:pair[1]):
        pairs=list(group); added=sum(y for y,p in pairs)
        true_positive+=added;total+=len(pairs)
        result+=(true_positive/total)*(added/positives)
    return result


def main():
    manifest=json.loads((EXP/'manifest.json').read_text())
    if digest(EXP/'spec.json')!=manifest['spec_sha256']:raise ValueError('spec mismatch')
    for name,expected in manifest['artifacts'].items():check_file(name,expected,EXP)
    for name,expected in manifest['source_sha256'].items():check_file(name,expected)
    summary=manifest['browser_summary'];check_file(summary['path'],summary['sha256'])
    if (ROOT/summary['path']).read_bytes()!=(EXP/'results.json').read_bytes():raise ValueError('browser/report differ')
    results=json.loads((EXP/'results.json').read_text())
    groups=defaultdict(list)
    with gzip.open(EXP/'predictions.csv.gz','rt',newline='') as stream:
        for row in csv.DictReader(stream):
            y,p=int(row['target']),float(row['probability'])
            if y not in (0,1) or not math.isfinite(p) or not 0<=p<=1:raise ValueError('invalid prediction')
            groups[(row['split'],row['model'])].append((y,p))
    checked=0
    for split, models in results['splits'].items():
        for name,metrics in models.items():
            rows=groups[(split,name)]
            if len(rows)!=metrics['decision_count']:raise ValueError('prediction population mismatch')
            values={'average_precision':average_precision(rows),'brier_score':sum((p-y)**2 for y,p in rows)/len(rows),'prevalence':sum(y for y,p in rows)/len(rows)}
            for key,value in values.items():
                expected=metrics[key]
                if (value is None)!=(expected is None) or value is not None and abs(value-expected)>1e-12:raise ValueError(f'metric mismatch: {split}/{name}/{key}')
            checked+=1
    print(f'Synthetic experiment integrity: hashes and {checked} split/model metric groups verified independently; no training performed.')


if __name__=='__main__':main()
