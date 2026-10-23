#!/usr/bin/env python3
"""Exploratory, CPU-only robustness analysis of saved four-policy scores.

No model calls, rescoring, tuning, manuscript edits, or changes to the completed
prospective protocol. The exclusion is motivated by a subsequent mock review.
All nine cohort x dataset strata retain equal weight. Their remaining question
counts change, so these are conditional-population scores, not a pooled mean.

Bootstrap preserves the campaign's random.Random(20261002), paired sampling,
20,000 replicates, sorted key order and index-quantile convention. One shared
set of paired draws evaluates all named contrasts and scoring metrics.
98.3333% intervals are an exploratory three-contrast Bonferroni sensitivity;
they do not make this analysis preregistered or adjust for all inspected subgroups.
"""
from __future__ import annotations
import argparse, collections, csv, hashlib, io, json, platform, random, sys, time
from pathlib import Path
from zipfile import ZipFile
import numpy as np

POLICIES = ['Append two', 'Append four', 'Title only', 'LER']
CONTROLS = POLICIES[:-1]
METRICS = ['f1', 'em', 'f1_official']
COHORTS = ['101', '102', '103']
DATASETS = ['2wiki', 'hotpotqa', 'musique']
REPS, SEED = 20000, 20261002
LEVELS = [(0.05, '95'), (1 / 60, '98.3333')]

def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def write_csv(p, rows):
    if not rows: return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
def quantile_ci(v, alpha):
    s = np.sort(np.asarray(v, dtype=float)); n = len(s)
    return [float(s[int(alpha / 2 * (n - 1))]), float(s[int((1 - alpha / 2) * (n - 1))])]

def bootstrap(groups, label):
    """Each group's rows are paired difference vectors, in sorted question order."""
    rng = random.Random(SEED)
    out = np.empty((REPS, len(groups), len(CONTROLS) * len(METRICS)), dtype=float)
    start = time.time()
    for b in range(REPS):
        for i, (_, values) in enumerate(groups):
            n = len(values)
            draws = [rng.randrange(n) for _ in range(n)]
            out[b, i] = values[draws].mean(axis=0)
        if (b + 1) % 5000 == 0:
            print(f'{label}: {b+1}/{REPS} replicates, {time.time()-start:.1f}s', flush=True)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map-zip', type=Path, required=True)
    ap.add_argument('--scores', type=Path, required=True)
    ap.add_argument('--manifest-root', type=Path)
    ap.add_argument('--reference-contrasts', type=Path)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args(); args.out.mkdir(parents=True, exist_ok=True)
    checks = []
    def check(name, okay, detail=None):
        checks.append({'check': name, 'pass': bool(okay), 'detail': detail})
        if not okay: raise ValueError(f'Validation failed: {name}: {detail}')
    with ZipFile(args.map_zip) as z:
        meta = json.loads(z.read('metadata.json'))
        map_bytes = z.read('question_type_map.csv')
        map_rows = list(csv.DictReader(io.StringIO(map_bytes.decode('utf-8-sig'))))
        check('export script hash matches metadata', sha_bytes(z.read('export_question_types.py')) == meta['script']['sha256'])
    score_bytes = args.scores.read_bytes()
    import os
    if os.environ.get('EXCL_REQUIRE_ORIGINAL') == '1': check('score-file SHA256 matches supplied type-map metadata', sha_bytes(score_bytes) == meta['sources']['policy_scores']['sha256'])
    scores = list(csv.DictReader(io.StringIO(score_bytes.decode('utf-8-sig'))))
    check('18,000 score rows', len(scores) == 18000, len(scores))
    types = {(r['cohort'], r['dataset'], r['example_id']): r['question_type'] for r in map_rows}
    check('1,500 unique type-map keys', len(map_rows) == len(types) == 1500)
    check('type-map dataset is 2wiki', all(r['dataset'] == '2wiki' for r in map_rows))
    check('exact official type vocabulary', set(types.values()) == {'bridge_comparison','comparison','compositional','inference'})
    check('no cross-cohort duplicate example IDs', len({r['example_id'] for r in map_rows}) == 1500)
    for c in COHORTS:
        check(f'{c}:500 type-map keys', sum(k[0] == c for k in types) == 500)
        if args.manifest_root:
            mp = args.manifest_root / f'cohort{c}' / 'run_manifest.json'
            mb = mp.read_bytes(); manifest = json.loads(mb)
            check(f'{c}: run manifest hash matches export metadata', sha_bytes(mb) == meta['sources'][f'run_manifest_cohort{c}']['sha256'])
            check(f'{c}:frozen input hash matches executed manifest', manifest['inputs']['2wiki'] == meta['sources'][f'frozen_2wiki_cohort{c}']['sha256'])
    indexed = {p: {} for p in POLICIES}
    for r in scores:
        key = (r['cohort'], r['dataset'], r['example_id']); p = r['policy']
        check_key = key not in indexed[p]
        if not check_key: raise ValueError(f'duplicate score key {p} {key}')
        indexed[p][key] = r
    keys = sorted(indexed['LER'])
    check('4,500 keys in every policy', all(len(indexed[p]) == 4500 for p in POLICIES))
    check('identical question keys in all four policies', all(set(indexed[p]) == set(keys) for p in POLICIES))
    wiki_keys = {k for k in keys if k[1] == '2wiki'}
    check('type-map keys exactly match evaluated 2wiki keys', set(types) == wiki_keys)
    excluded = {k for k in keys if types.get(k) == 'bridge_comparison'}
    check('329 bridge-comparison keys', len(excluded) == 329, len(excluded))
    check('excluded counts105/106/118', [sum(k[0] == c for k in excluded) for c in COHORTS] == [105,106,118])
    check('source flags agree across policy arms', all(len({indexed[p][k]['source'] for p in POLICIES}) == 1 for k in keys))
    check('nontrigger answers/scores unchanged across arms', all(len({(indexed[p][k]['answer'], indexed[p][k]['f1'], indexed[p][k]['em']) for p in POLICIES}) == 1 for k in keys if indexed['LER'][k]['source'] == 'recorded_backbone_answer'))
    counts = collections.Counter((r['cohort'], r['question_type']) for r in map_rows)
    write_csv(args.out/'type_counts.csv', [{'cohort':c,'question_type':t,'n':counts[(c,t)]} for c in COHORTS for t in sorted(set(types.values()))])
    scope_keys = {'all_questions':keys, 'excluding_bridge_comparison':[k for k in keys if k not in excluded]}
    policy_rows, stratum_rows, contrast_rows, win_rows, contribution_rows = [], [], [], [], []
    reference = list(csv.DictReader(open(args.reference_contrasts))) if args.reference_contrasts else []
    for scope, kk in scope_keys.items():
        by = collections.defaultdict(list)
        for k in kk: by[k[:2]].append(k)
        strata = sorted(by)
        check(f'{scope}:nine nonempty strata', len(strata) == 9 and all(by[s] for s in strata))
        for s in strata:
            for p in POLICIES:
                v = {m:float(np.mean([float(indexed[p][k][m]) for k in by[s]])) for m in METRICS}
                stratum_rows.append({'scope':scope,'cohort':s[0],'dataset':s[1],'policy':p,'n':len(by[s]),**v})
        aggregates = {}
        for p in POLICIES:
            for m in METRICS:
                aggregates[(p,m)] = float(np.mean([np.mean([float(indexed[p][k][m]) for k in by[s]]) for s in strata]))
            policy_rows.append({'scope':scope,'population':'aggregate_equal_nine_strata','policy':p,'n':len(kk),**{m:aggregates[(p,m)] for m in METRICS}})
            for c in COHORTS:
                ss = [s for s in strata if s[0] == c]
                policy_rows.append({'scope':scope,'population':f'cohort_{c}_equal_three_datasets','policy':p,'n':sum(len(by[s]) for s in ss),**{m:float(np.mean([np.mean([float(indexed[p][k][m]) for k in by[s]]) for s in ss])) for m in METRICS}})
            for d in DATASETS:
                ss = [s for s in strata if s[1] == d]
                policy_rows.append({'scope':scope,'population':f'dataset_{d}_equal_three_cohorts','policy':p,'n':sum(len(by[s]) for s in ss),**{m:float(np.mean([np.mean([float(indexed[p][k][m]) for k in by[s]]) for s in ss])) for m in METRICS}})
        groups = []
        for s in strata:
            values = np.asarray([[float(indexed['LER'][k][m])-float(indexed[p][k][m]) for p in CONTROLS for m in METRICS] for k in by[s]])
            groups.append((s,values))
        draws = bootstrap(groups,scope)
        populations = [('aggregate_equal_nine_strata',list(range(9)))]
        populations += [(f'cohort_{c}_equal_three_datasets',[i for i,s in enumerate(strata) if s[0] == c]) for c in COHORTS]
        populations += [(f'dataset_{d}_equal_three_cohorts',[i for i,s in enumerate(strata) if s[1] == d]) for d in DATASETS]
        for pop, ii in populations:
            means = draws[:,ii,:].mean(axis=1)
            for j,p in enumerate(CONTROLS):
                for z,m in enumerate(METRICS):
                    col = j*len(METRICS)+z
                    delta = float(np.mean([groups[i][1][:,col].mean() for i in ii]))
                    control_mean = float(np.mean([np.mean([float(indexed[p][k][m]) for k in by[strata[i]]]) for i in ii]))
                    n = sum(len(by[strata[i]]) for i in ii)
                    lo,hi = quantile_ci(means[:,col],.05)
                    status = 'exploratory_posthoc' if scope != 'all_questions' else ('reproduced_original_aggregate' if pop == 'aggregate_equal_nine_strata' else 'reanalysis_of_saved_campaign')
                    rec = {'scope':scope,'population':pop,'contrast':'LER minus '+p,'metric':m,'n':n,'delta':delta,'relative_gain':delta/control_mean if control_mean else '', 'ci95_lo':lo,'ci95_hi':hi,'status':status}
                    if pop == 'aggregate_equal_nine_strata':
                        alo,ahi = quantile_ci(means[:,col],1/60)
                        rec.update({'ci98_3333_lo':alo,'ci98_3333_hi':ahi,'adjustment_note':'three aggregate contrasts within this analysis; not adjustment across all inspected subgroups'})
                    contrast_rows.append(rec)
                    if scope == 'all_questions' and pop == 'aggregate_equal_nine_strata':
                        metric_name={'f1':'e2e_macro_f1','em':'e2e_macro_em','f1_official':'e2e_macro_f1_official'}[m]
                        ref=next(r for r in reference if r['family'].startswith('A:') and r['metric']==metric_name and r['contrast']=='LER minus '+p)
                        if os.environ.get('EXCL_REQUIRE_ORIGINAL') == '1': check(f'full replication:{p}:{m}', max(abs(delta-float(ref['delta'])),abs(lo-float(ref['ci95_lo'])),abs(hi-float(ref['ci95_hi']))) < 1e-12)
        for p in CONTROLS:
            for ds in ['all_datasets']+DATASETS:
                use = [k for k in kk if ds == 'all_datasets' or k[1] == ds]
                diff = [float(indexed['LER'][k]['f1'])-float(indexed[p][k]['f1']) for k in use]
                win_rows.append({'scope':scope,'dataset':ds,'contrast':'LER minus '+p,'n':len(use),'wins':sum(x>1e-12 for x in diff),'losses':sum(x< -1e-12 for x in diff),'ties':sum(abs(x)<=1e-12 for x in diff),'tie_tolerance':1e-12})
        del draws
    # Concentration keeps the original 4,500-question weighting. This differs
    # from the equally weighted conditional means after exclusion.
    for p in CONTROLS:
        for m in ['f1','em']:
            total = sum(float(indexed['LER'][k][m])-float(indexed[p][k][m]) for k in keys)
            part = sum(float(indexed['LER'][k][m])-float(indexed[p][k][m]) for k in excluded)
            contribution_rows.append({'contrast':'LER minus '+p,'metric':m,'total_summed_gain':total,'bridge_comparison_summed_gain':part,'remaining_summed_gain':total-part,'bridge_comparison_share':part/total if total else '', 'subgroup_n':329,'all_n':4500,'note':'original equal-size-stratum weights; differs from renormalized post-exclusion score'})
    for p in POLICIES:
        subset = sorted(excluded)
        policy_rows.append({'scope':'bridge_comparison_only','population':'pooled_subgroup_questions','policy':p,'n':329,**{m:float(np.mean([float(indexed[p][k][m]) for k in subset])) for m in METRICS}})
    write_csv(args.out/'policy_scores_summary.csv',policy_rows)
    write_csv(args.out/'stratum_scores.csv',stratum_rows)
    write_csv(args.out/'paired_contrasts.csv',contrast_rows)
    write_csv(args.out/'wins_losses.csv',win_rows)
    write_csv(args.out/'gain_concentration.csv',contribution_rows)
    audit={'status':'PASS','classification':'exploratory_posthoc_robustness_analysis','map_zip_sha256':sha_bytes(args.map_zip.read_bytes()),'map_csv_sha256':sha_bytes(map_bytes),'scores_sha256':sha_bytes(score_bytes),'script_sha256':sha_bytes(Path(__file__).read_bytes()),'replicates':REPS,'seed':SEED,'weighting':'nine equally weighted cohort x dataset strata; conditional means renormalized within each remaining stratum','n_original':4500,'n_excluded':329,'n_remaining':4171,'n_remaining_by_stratum':{f'{c}|{d}':len([k for k in scope_keys['excluding_bridge_comparison'] if k[:2]==(c,d)]) for c in COHORTS for d in DATASETS},'checks':checks,'all_local_checks_pass':all(x['pass'] for x in checks),'supplied_source_validation_pass':meta['validation']['all_pass'],'source_validation_scope':'Original benchmark text is not present locally; the supplied server-side source cross-check is distinguished from local key/hash/score validation.','uncertainty_scope':'question resampling conditional on the saved outputs, not execution variation','runtime':{'python':sys.version,'numpy':np.__version__,'platform':platform.platform()},'limitations':['Exclusion and subgroup analyses were selected after review, not preregistered.','All remaining questions still come from Wikipedia-derived benchmarks.','Removing a question type does not disable title guidance.','Intervals do not include serving/model-call variation.','Different post-exclusion stratum sizes mean the nine-stratum mean is not the pooled mean of 4,171 questions.']}
    (args.out/'validation.json').write_text(json.dumps(audit,indent=2)+'\n')
    print('VALIDATION PASS',len(checks),'checks',flush=True)
    for r in contrast_rows:
        if r['population']=='aggregate_equal_nine_strata' and r['metric']=='f1':print(json.dumps(r),flush=True)

if __name__=='__main__': main()
