"""Check frozen inputs/predictions and score only shared original target loci."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decisions(records, truth):
    assert list(records) == list(truth) and len(truth) == 112
    result = {}
    for marker, probs in records.items():
        assert len(probs)==3 and all(math.isfinite(p) and 0<=p<=1 for p in probs)
        assert abs(sum(probs)-1) <= 0.000003
        gt = max(range(3),key=probs.__getitem__)
        actual = truth[marker]
        assert actual in (0,1,2)
        if probs[gt] >= 0.90:
            result[marker] = ("complete", gt, gt==actual)
            continue
        presence = (1-probs[2],1-probs[0])
        allele = int(presence[1]>presence[0])
        if presence[allele] >= 0.90:
            correct = actual<2 if allele==0 else actual>0
            result[marker] = ("partial",allele,correct)
        else:
            result[marker] = ("unresolved",None,None)
    return result


def main(work, dest, fits_root):
    dest.mkdir(parents=True, exist_ok=True)
    inputs = json.loads((work/"inputs.json").read_text())
    inference = json.loads((fits_root/"inference.json").read_text())
    fits = {(r["case"],r["arm"]):r for r in inference["runs"]}
    rows=[]
    evidence=[]
    for i in range(1,13):
        case=f"r{i:02}"
        truthfile=work/"scoring"/case/"truth.tsv"
        truth={m:int(n) for m,n in (line.split() for line in truthfile.read_text().splitlines())}
        row={"seed":22000+i}
        results={}
        matrix={}
        for arm in ("sparse","dense"):
            r=next(r for r in inputs if r["case"]==case and r["arm"]==arm)
            assert r["seed"]==row["seed"] and digest(truthfile)==r["target_truth_sha256"]
            indir=work/"inputs"/case/arm
            for name,k in (("family.ped","pedigree_sha256"),("observed.geno","genotypes_sha256"),("chr22.map","map_sha256")):
                assert digest(indir/name)==r[k]
            pos={s.split()[1]:j for j,s in enumerate((indir/"chr22.map").read_text().splitlines())}
            matrix[arm]={parts[0]:[parts[1+pos[m]] for m in truth] for parts in
                         (line.split() for line in (indir/"observed.geno").read_text().splitlines())}
            out=fits_root/case/arm
            pred=out/"anchor_predictions.tsv"
            fit=fits[case,arm]
            assert digest(pred)==fit["target_prediction_sha256"] and digest(out/"alpha.geno_prob.txt")==fit["raw_output_sha256"]
            with pred.open() as f:
                probs={v["marker"]:[float(v[k]) for k in ("p0","p1","p2")] for v in csv.DictReader(f,delimiter="\t")}
            outcomes=decisions(probs,truth)
            for state in ("complete","partial"):
                selected=[correct for tag, _, correct in outcomes.values() if tag==state]
                row[f"{arm}_{state}"]=len(selected)
                row[f"{arm}_{state}_correct"]=sum(selected)
            row[f"{arm}_unresolved"]=sum(state=="unresolved" for state,_,_ in outcomes.values())
            assert sum(row[f"{arm}_{k}"] for k in ("complete","partial","unresolved"))==112
            results[arm]=outcomes
            evidence.append({**r,**fit})
        assert matrix["sparse"]==matrix["dense"] and len(matrix["sparse"])==18 and "synthetic-vlad-iii" not in matrix["dense"]
        s,d=results["sparse"],results["dense"]
        row["complete_gained"]=sum(s[m][0]!="complete" and d[m][0]=="complete" for m in truth)
        row["complete_lost"]=sum(s[m][0]=="complete" and d[m][0]!="complete" for m in truth)
        row["common_complete_disagree"]=sum(s[m][0]==d[m][0]=="complete" and s[m][1]!=d[m][1] for m in truth)
        for key in ("complete","complete_correct","partial","partial_correct","unresolved"):
            row["delta_"+key]=row["dense_"+key]-row["sparse_"+key]
        assert row["delta_complete"]==row["complete_gained"]-row["complete_lost"]
        rows.append(row)
    with (dest/"per_seed.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader();writer.writerows(rows)
    report={"n_seeds":len(rows),"loci_per_seed":112,"n_evaluated":len(rows)*112,"arms":{}}
    for arm in ("sparse","dense"):
        totals={key:sum(r[arm+"_"+key] for r in rows) for key in
                ("complete","complete_correct","partial","partial_correct","unresolved")}
        for key in ("complete","partial"):
            totals[key+"_conditional_accuracy"]=totals[key+"_correct"]/totals[key] if totals[key] else None
        totals["complete_fraction"]=totals["complete"]/report["n_evaluated"]
        totals["joint_correct_complete_fraction"]=totals["complete_correct"]/report["n_evaluated"]
        totals["posterior_accepted_allele_slots"]=2*totals["complete"]+totals["partial"]
        report["arms"][arm]=totals
    report["paired_seed_delta"]={}
    for k in ("complete","complete_correct","partial","partial_correct","unresolved"):
        deltas=[r["delta_"+k] for r in rows]
        report["paired_seed_delta"][k]={"min":min(deltas),"median":median(deltas),"mean":mean(deltas),
                                       "max":max(deltas),"positive":sum(v>0 for v in deltas),
                                       "negative":sum(v<0 for v in deltas),"unchanged":deltas.count(0)}
    report["complete_switches"]={k:sum(r[k] for r in rows) for k in ("complete_gained","complete_lost","common_complete_disagree")}
    (dest/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
    (dest/"evidence.json").write_text(json.dumps({**{k:v for k,v in inference.items() if k!="runs"},
                                                  "runs":evidence},indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("destination",type=Path)
    p.add_argument("--fits",type=Path,help="alternative frozen predictions directory")
    a=p.parse_args();main(a.work,a.destination,a.fits or a.work/"fits")
