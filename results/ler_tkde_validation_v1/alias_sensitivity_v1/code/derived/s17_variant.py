#!/usr/bin/env python3
"""CPU-only exploratory reanalysis. No inference or network calls.

Run: OPENBLAS_NUM_THREADS=1 python analyze_saved_data.py
Inputs and outputs are relative to this script; see ANALYSIS_PLAN.txt.
"""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
import os
INP, OUT = Path(os.environ['S17_INPUTS']), Path(os.environ['S17_OUT'])
OUT.mkdir(exist_ok=True)
KEY = ['cohort', 'dataset', 'example_id']
POLICIES = ['Baseline', 'Append two', 'Append four', 'Title only', 'LER']
REPS = 20000
ALPHA_ADJ = .05 / 24
checks = []


def check(name, condition, **detail):
    checks.append({'check': name, 'passed': bool(condition), **detail})
    if not condition:
        raise AssertionError(name + ': ' + str(detail))


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, default=lambda x: x.item() if hasattr(x, 'item') else str(x)) + '\n')


def csv_out(name, rows):
    pd.DataFrame(rows).to_csv(OUT / name, index=False)


def interval(x, adjusted=False):
    a = ALPHA_ADJ if adjusted else .05
    return np.quantile(x, [a / 2, 1 - a / 2], method='linear')


def balanced_mean(d, columns):
    return d.groupby(['cohort', 'dataset'], sort=True)[columns].mean().mean()


def bootstrap_categories(d, columns, seed):
    """Exact paired question bootstrap for categorical sufficient statistics."""
    rng = np.random.default_rng(seed)
    draws = np.zeros((REPS, len(columns)), dtype=float)
    groups = list(d.groupby(['cohort', 'dataset'], sort=True))
    for _, g in groups:
        values, counts = np.unique(g[columns].to_numpy(dtype=np.int8), axis=0, return_counts=True)
        for start in range(0, REPS, 1000):
            n = min(1000, REPS - start)
            weights = rng.multinomial(len(g), counts / len(g), size=n)
            draws[start:start+n] += (weights @ values) / len(g) / len(groups)
    return draws


scores = pd.read_csv(INP / 'policy_scores.csv', keep_default_na=False)
repairs = pd.read_json(INP / 'repair_outputs.jsonl', lines=True)
ledger = pd.read_csv(INP / 'request_ledger.csv', keep_default_na=False)
types = pd.read_csv(INP / 'question_type_map.csv', keep_default_na=False)
resources = pd.read_csv(INP / 'resources.csv', keep_default_na=False)
diag = pd.read_csv(INP / 'title_link_diagnostics.csv', keep_default_na=False)

check('policy rows complete and unique', len(scores) == 18000 and not scores.duplicated(KEY + ['policy']).any())
check('four expected policies', set(scores.policy) == set(POLICIES[1:]))
check('repair rows complete and unique', len(repairs) == 5848 and not repairs.duplicated(KEY + ['policy']).any())
check('request ledger complete and unique', len(ledger) == 9603 and not ledger.duplicated(['cohort', 'request_id']).any())
check('requests error free and stop normally', (ledger.error == '').all() and (ledger.done_reason == 'stop').all())
check('nonempty answers', (scores.answer != '').all())
check('binary exact labels', set(scores.em).issubset({0., 1.}) and set(scores.em_official).issubset({0., 1.}))
check('F1 in range', scores.f1.between(0, 1).all() and scores.f1_official.between(0, 1).all())

base = scores[scores.policy == 'LER'].copy()
base['trigger'] = base.source == 'new_repair_output'
check('trigger population', base.trigger.sum() == 1462 and (~base.trigger).sum() == 3038)
check('cohort trigger counts', base.groupby('cohort').trigger.sum().to_dict() == {101: 473, 102: 496, 103: 493})
nontrigger = scores[scores.source == 'recorded_backbone_answer']
check('nontrigger outputs and scores identical', nontrigger.groupby(KEY)[['answer', 'f1', 'em', 'f1_official', 'em_official']].nunique().eq(1).all().all())
check('strata balanced', base.groupby(['cohort', 'dataset']).size().eq(500).all())
base['policy'] = 'Baseline'
base.loc[base.trigger, 'answer'] = 'NOT_FOUND'
base.loc[base.trigger, ['f1', 'em', 'f1_official', 'em_official']] = 0
all_scores = pd.concat([scores, base.drop(columns='trigger')], ignore_index=True)
all_scores['answered'] = all_scores.answer != 'NOT_FOUND'
check('abstentions score zero', all_scores.loc[~all_scores.answered, ['em', 'f1', 'em_official', 'f1_official']].eq(0).all().all())

joined = scores.merge(repairs, on=KEY+['policy'], how='left', suffixes=('', '_repair'), validate='one_to_one')
tr = joined.source == 'new_repair_output'
check('repair export agrees with policy scores', joined.loc[tr, 'answer'].eq(joined.loc[tr, 'answer_repair']).all())
check('repair export covers exactly triggers', joined.loc[tr, 'strict'].notna().all() and joined.loc[~tr, 'strict'].isna().all())
strict = scores.copy()
strict['keep'] = [bool(x['strict_admit']) if isinstance(x, dict) else True for x in joined['strict']]
drop = (strict.source == 'new_repair_output') & (strict.answer != 'NOT_FOUND') & ~strict.keep
strict.loc[drop, 'answer'] = 'NOT_FOUND'
strict.loc[drop, ['f1', 'em', 'f1_official', 'em_official']] = 0
strict['answered'] = strict.answer != 'NOT_FOUND'

flat_costs = pd.DataFrame([dict(zip(KEY+['policy'], [r[k] for k in KEY+['policy']]), **r['cost']) for r in repairs.to_dict('records')])
for field, ledger_field in [('prompt_tokens', 'prompt_tokens'), ('completion_tokens', 'completion_tokens'), ('generation_calls', None)]:
    expected = ledger.groupby(KEY+['policy'])[ledger_field].sum() if ledger_field else ledger.groupby(KEY+['policy']).size()
    actual = flat_costs.set_index(KEY+['policy'])[field].sort_index()
    check('per-repair ' + field + ' reconciles', np.array_equal(actual.to_numpy(), expected.sort_index().to_numpy()))
refs = [(r['cohort'], rid) for r in repairs.to_dict('records') for rid in r['request_ids']]
check('each request referenced once', len(refs) == len(set(refs)) == len(ledger) and set(refs) == set(zip(ledger.cohort, ledger.request_id)))

# One row per question, with paired categorical outcomes for all policies.
wide = base[KEY+['trigger']].merge(types, on=KEY, how='left', validate='one_to_one')
wide['excluded'] = (wide.dataset == '2wiki') & (wide.question_type == 'bridge_comparison')
check('exclusion population', int(wide.excluded.sum()) == 329)
columns = []
for i, policy in enumerate(POLICIES):
    d = all_scores[all_scores.policy == policy][KEY+['em', 'answered', 'f1', 'em_official']].rename(columns={'em':f'E{i}', 'answered':f'A{i}', 'f1':f'F{i}', 'em_official':f'O{i}'})
    wide = wide.merge(d, on=KEY, validate='one_to_one')
    columns += [f'E{i}', f'A{i}']
    if i:
        d = strict[strict.policy == policy][KEY+['em','answered','f1']].rename(columns={'em':f'SE{i}', 'answered':f'SA{i}', 'f1':f'SF{i}'})
        wide = wide.merge(d, on=KEY, validate='one_to_one')
        columns += [f'SE{i}', f'SA{i}']
wide[columns] = wide[columns].astype(int)
scorer_rows=[]
for i,p in enumerate(POLICIES):
    mismatch=wide[f'E{i}'].ne(wide[f'O{i}'])
    scorer_rows.append({'policy':p,'disagreements':int(mismatch.sum()),'project_exact_official_nonexact':int((wide[f'E{i}'].eq(1)&wide[f'O{i}'].eq(0)).sum()),'project_nonexact_official_exact':int((wide[f'E{i}'].eq(0)&wide[f'O{i}'].eq(1)).sum()),'disagreements_on_triggers':int((mismatch&wide.trigger).sum())})
csv_out('scorer_disagreement.csv',scorer_rows)
csv_out('scorer_disagreement_items.csv',scores.loc[scores.em.ne(scores.em_official),KEY+['policy','source','answer','em','em_official']])
check('scorer differences shared by all policies',all((wide[f'E{i}']-wide[f'O{i}']).eq(wide.E0-wide.O0).all() for i in range(1,5)))
if os.environ.get('S17_REQUIRE_ORIGINAL') == '1': check('original baseline reproduced', abs(wide.F0.mean() - .5033) < .00005)
for policy, target in {'LER':.6243, 'Append two':.5789, 'Append four':.6154, 'Title only':.6084}.items():
    if os.environ.get('S17_REQUIRE_ORIGINAL') == '1': check(policy + ' F1 reproduced', abs(wide[f'F{POLICIES.index(policy)}'].mean() - target) < .00005)

policy_rows, contrast_rows, filter_rows, population_rows = [], [], [], []
for label, pop, seed in [('full', wide, 20261021), ('exclude_bridge_comparison', wide[~wide.excluded].copy(), 20261022)]:
    print('Bootstrapping', label, len(pop), flush=True)
    draws = bootstrap_categories(pop, columns, seed)
    draw = {c:draws[:,j] for j,c in enumerate(columns)}
    point = balanced_mean(pop, columns)
    for stratum, g in pop.groupby(['cohort','dataset']):
        population_rows.append({'population':label, 'cohort':stratum[0], 'dataset':stratum[1], 'n':len(g), 'weight':1/9})
    for i, policy in enumerate(POLICIES):
        e,a = point[f'E{i}'],point[f'A{i}']
        er,ar = draw[f'E{i}'],draw[f'A{i}']
        precision = e/a if a else np.nan
        lo,hi=interval(er/ar)
        row={'population':label,'policy':policy,'n':len(pop),'answered_count':int(pop[f'A{i}'].sum()),'exact_count':int(pop[f'E{i}'].sum()),'nonexact_answered_count':int((pop[f'A{i}']-pop[f'E{i}']).sum()),'macro_f1':float(balanced_mean(pop,[f'F{i}']).iloc[0]),'macro_em':e,'macro_coverage':a,'exact_accuracy_among_answers_weighted':precision,'precision_ci95_low':lo,'precision_ci95_high':hi}
        trigger_pop=pop[pop.trigger]
        row.update(new_answered=int(trigger_pop[f'A{i}'].sum()),new_exact=int(trigger_pop[f'E{i}'].sum()),new_nonexact=int((trigger_pop[f'A{i}']-trigger_pop[f'E{i}']).sum()))
        for c in [.5,1,2]: row[f'penalized_c{c}']=(1+c)*e-c*a
        policy_rows.append(row)
        if i:
            se,sa=point[f'SE{i}'],point[f'SA{i}']
            kept = trigger_pop[f'SA{i}'].sum()
            kept_exact = trigger_pop[f'SE{i}'].sum()
            filter_rows.append({'population':label,'policy':policy,'p1_new_answers':row['new_answered'],'p1_new_exact':row['new_exact'],'p2_kept_new_answers':int(kept),'p2_kept_new_exact':int(kept_exact),'dropped_exact':int(trigger_pop[f'E{i}'].sum()-kept_exact),'dropped_nonexact':int((trigger_pop[f'A{i}']-trigger_pop[f'E{i}']).sum()-(kept-kept_exact)),'p1_new_exact_precision_pooled':row['new_exact']/row['new_answered'] if row['new_answered'] else None,'p2_new_exact_precision_pooled':kept_exact/kept if kept else None,'p1_macro_f1':row['macro_f1'],'p2_macro_f1':float(balanced_mean(pop,[f'SF{i}']).iloc[0]),'p1_macro_coverage':a,'p2_macro_coverage':sa,'p1_overall_exact_precision_weighted':precision,'p2_overall_exact_precision_weighted':se/sa})
    for j, control in enumerate(POLICIES[:-1]):
        for c in [.5,1,2]:
            diff=(1+c)*(point.E4-point[f'E{j}'])-c*(point.A4-point[f'A{j}'])
            boot=(1+c)*(draw['E4']-draw[f'E{j}'])-c*(draw['A4']-draw[f'A{j}'])
            lo,hi=interval(boot); alo,ahi=interval(boot,True)
            contrast_rows.append({'population':label,'contrast':'LER - '+control,'penalty':c,'difference':diff,'ci95_low':lo,'ci95_high':hi,'ci_bonferroni24_low':alo,'ci_bonferroni24_high':ahi,'adjusted_confidence':1-ALPHA_ADJ,'replicates':REPS,'seed':seed})

csv_out('policy_outcomes.csv',policy_rows)
csv_out('penalized_contrasts.csv',contrast_rows)
csv_out('strict_filter.csv',filter_rows)
csv_out('population_weights.csv',population_rows)

# The initial baseline error population, by exact-match benchmark outcomes.
error_rows=[]
for label,pop in [('pooled',wide)]+[(ds,g) for ds,g in wide.groupby('dataset')]:
    exact=int(pop.E0.sum()); wrong=int((pop.A0-pop.E0).sum()); abst=int((1-pop.A0).sum())
    error_rows.append({'population':label,'questions':len(pop),'exact':exact,'nonexact_answered':wrong,'abstained':abst,'abstentions_share_of_nonexact_or_abstained':abst/(wrong+abst),'initial_nonexact_answers_unchanged_by_LER':wrong})
csv_out('baseline_error_population.csv',error_rows)

# Dataset-specific outcomes, descriptive only.
dsrows=[]
for (cohort,ds),g in wide.groupby(['cohort','dataset']):
    for i,p in enumerate(POLICIES):
        t=g[g.trigger]
        row={'cohort':cohort,'dataset':ds,'policy':p,'questions':len(g),'triggers':len(t),'coverage':g[f'A{i}'].mean(),'f1':g[f'F{i}'].mean(),'em':g[f'E{i}'].mean(),'new_answers':int(t[f'A{i}'].sum()),'new_exact':int(t[f'E{i}'].sum()),'new_nonexact':int((t[f'A{i}']-t[f'E{i}']).sum())}
        for c in [.5,1,2]:row[f'penalized_gain_vs_baseline_c{c}']=((1+c)*(g[f'E{i}']-g.E0)-c*(g[f'A{i}']-g.A0)).mean()
        dsrows.append(row)
csv_out('stratum_outcomes.csv',dsrows)

# Mechanism metadata belongs only to the older 473-trigger cohort-1 study.
title_rows=[]
for label,g in [('pooled',diag)]+list(diag.groupby('dataset')):
    linked=int(g.linked_candidates.sum()); gold=int(g.linked_candidates_that_are_gold.sum())
    title_rows.append({'dataset':label,'triggers':len(g),'triggers_with_any_link':int((g.linked_candidates>0).sum()),'match_prevalence':float((g.linked_candidates>0).mean()),'linked_candidates':linked,'linked_candidates_annotated_gold':gold,'candidate_gold_precision':gold/linked if linked else None,'linked_candidates_gt2_triggers':int((g.linked_candidates>2).sum()),'triggers_missing_support':int((g.missing_gold_groups>0).sum()),'all_four_selectors_same_set':int(g.all_four_arms_same_selection.astype(str).str.lower().eq('true').sum())})
csv_out('title_signal_cohort1.csv',title_rows)
original_factorial=json.loads((INP/'factorial_raw.json').read_text())
for row in title_rows:
    if row['dataset']=='pooled':continue
    old=original_factorial['linked_candidate_gold_overlap_by_dataset'][row['dataset']]
    check('title diagnostics reproduce '+row['dataset'],row['linked_candidates']==old['linked_candidates'] and row['linked_candidates_annotated_gold']==old['linked_candidates_that_are_gold'])

# Reconcile fresh repair costs independently of the old whole-pool execution.
costrows=[]
for p,g in repairs.groupby('policy'):
    cost=pd.DataFrame(g.cost.to_list());tim=pd.DataFrame(g.timing.to_list())
    row={'policy':p,'triggers':len(g),'prompt_tokens_per_trigger':cost.prompt_tokens.sum()/len(g),'output_tokens_per_trigger':cost.completion_tokens.sum()/len(g),'calls_per_trigger':cost.generation_calls.sum()/len(g),'selection_s_per_trigger':tim.selection_s.mean(),'ce_s_per_trigger':tim.ce_score_s.mean(),'reader_s_per_trigger':tim.reader_s.mean(),'measured_repair_s_per_trigger':tim.total_repair_latency_s.mean(),'ce_share_of_measured_repair_time':tim.ce_score_s.sum()/tim.total_repair_latency_s.sum(),'timing_scope':'fresh interleaved repair; caching not isolated; shared preparation excluded'}
    check('CE is part of selection '+p,(tim.ce_score_s<=tim.selection_s+1e-8).all())
    # The source runner reads perf_counter separately for arm_wall and total.
    overhead=tim.total_repair_latency_s-tim.selection_s-tim.arm_wall_s
    check('total repair includes selection '+p,(overhead>=-1e-8).all() and (overhead<.01).all(),max_timer_gap_s=float(overhead.max()))
    row['mean_separate_timer_gap_s']=float(overhead.mean())
    costrows.append(row)
csv_out('fresh_repair_costs.csv',costrows)

account=json.loads((INP/'cost_reconciliation.json').read_text())
write_json('original_accounting_record.json',account)
check('source original accounting reports PASS',account['status']=='PASS' and not account['problems'])
original_cost=[]
for p,role in [('LER','LER_MATCHED'),('Whole pool','POOL_MATCHED')]:
    initial=sum(c['role_totals']['backbone']['summed_request_latency_s']+c['cross_encoder']['backbone_ce_s'] for c in account['cohorts'].values())
    repair=sum(c['role_totals'][role]['summed_request_latency_s']+c['cross_encoder'].get(role+'_ce_s',0) for c in account['cohorts'].values())
    original_cost.append({'policy':p,'repair_request_plus_ce_s_per_trigger':repair/1462,'whole_policy_request_plus_ce_s_per_question':(initial+repair)/4500,'scope':'recomputed from original reconciliation totals, not a new replay; excludes index access and other unrecorded overhead'})
csv_out('original_cost_summary.csv',original_cost)
prov=json.loads((INP/'refusal_provenance.json').read_text())
write_json('refusal_provenance_record.json',prov)
check('source original refusal replay reports PASS',prov['status']=='PASS' and not prov['problems'])

# Human-review preparation: 200 questions stratified across dataset and outcome.
# The exported file provides keys for fetching question/prompt/raw response text;
# that text is absent from the portable package, so no labels are fabricated.
audit=wide[wide.trigger].copy()
audit['LER_outcome']=np.select([audit.A4.eq(0),audit.E4.eq(1),audit.F4.gt(0)],['abstained','exact','partial'],default='zero')
audit['selection_hash']=[hashlib.sha256(('LER-human-audit-20261021:'+str(c)+':'+ds+':'+qid).encode()).hexdigest() for c,ds,qid in audit[KEY].itertuples(index=False,name=None)]
groups=[g.sort_values('selection_hash').copy() for _,g in audit.groupby(['dataset','LER_outcome'],sort=True)]
chosen=[];pos=0
while len(chosen)<200:
    advanced=False
    for g in groups:
        if pos<len(g) and len(chosen)<200:
            chosen.append(g.iloc[pos]);advanced=True
    if not advanced:break
    pos+=1
audit=pd.DataFrame(chosen)[KEY+['LER_outcome','selection_hash']].reset_index(drop=True)
audit['audit_id']=[f'A{i+1:03d}' for i in range(len(audit))]
sampling=[]
for g in groups:
    ds,outcome=g.iloc[0][['dataset','LER_outcome']]
    n=int(((audit.dataset==ds)&(audit.LER_outcome==outcome)).sum())
    sampling.append({'dataset':ds,'LER_outcome':outcome,'population_questions':len(g),'sample_questions':n,'inclusion_probability':n/len(g),'inverse_probability_weight':len(g)/n})
csv_out('human_audit_sampling_weights.csv',sampling)
audit_rows=[];keyrows=[]
for a in audit.to_dict('records'):
    item=scores[(scores.cohort==a['cohort'])&(scores.dataset==a['dataset'])&(scores.example_id==a['example_id'])]
    pair=['LER','Append two']
    if int(a['selection_hash'][0],16)%2:pair.reverse()
    for slot,p in zip(['X','Y'],pair):
        r=item[item.policy==p].iloc[0]
        audit_rows.append({'audit_id':a['audit_id'],'candidate':slot,'cohort':a['cohort'],'dataset':a['dataset'],'example_id':a['example_id'],'answer':r.answer,'question_text':'NEEDS_SOURCE_EXPORT','displayed_evidence':'NEEDS_SOURCE_EXPORT','correctness_annotator_1':'','support_annotator_1':'','correctness_annotator_2':'','support_annotator_2':'','adjudicated_label':'','notes':''})
        keyrows.append({'audit_id':a['audit_id'],'candidate':slot,'policy':p,'benchmark_em':r.em,'benchmark_f1':r.f1,'sampling_outcome_LER':a['LER_outcome']})
csv_out('human_audit_template.csv',audit_rows)
csv_out('human_audit_key_do_not_show_annotators.csv',keyrows)
check('human audit unique paired questions',len(audit)==200 and not audit.duplicated(KEY).any() and len(audit_rows)==400)

hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(INP.iterdir()) if p.is_file()}
write_json('input_hashes.json',hashes)
write_json('validation.json',{'status':'PASS','checks':checks,'checks_passed':len(checks),'no_new_inference':True,'new_study_outputs_accessed':False,'statistical_scope':'post hoc paired question bootstrap conditional on saved executions','python':sys.version,'numpy':np.__version__,'pandas':pd.__version__})
print('PASS:',len(checks),'checks',flush=True)
print(pd.DataFrame(policy_rows).to_string(index=False),flush=True)
print(pd.DataFrame(contrast_rows).to_string(index=False),flush=True)
