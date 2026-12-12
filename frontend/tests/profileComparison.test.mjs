import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
const read = path => readFileSync(new URL(`../src/${path}`, import.meta.url), 'utf8');
const js = ts.transpileModule(read('utils/profileComparison.ts'), {compilerOptions: {module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022}}).outputText;
const { comparisonTier, profileComparisonIds, annualProfileBudget } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const ready = (id, status = 'satisfied') => ({id, status, evaluationPerformed: true, reasoningEngine: 'swi_prolog', evidenceAudit: {evidence_status: 'ready'}});
test('only evidence-ready SWI-Prolog results are met/not met', () => {
  assert.equal(comparisonTier(ready('a')), 'met');
  assert.equal(comparisonTier(ready('a','violated')), 'not_met');
  for (const patch of [{evaluationPerformed:false},{reasoningEngine:'python'},{evidenceAudit:undefined},{geographyUncertain:true},{error:'engine failure'},{status:'unknown'},{status:'conditional'}]) assert.equal(comparisonTier({...ready('a'),...patch}),'review');
  assert.equal(comparisonTier({...ready('a'),evaluationPerformed:false,boundedInitial:{status:'eligible'}}),'review');
});
test('shortlist prefers met, then review; excludes failures and other preferences', () => {
  const rows = [ready('unknown','unknown'),ready('fail','violated'),ready('outside'),ready('A'),ready('B'),ready('unfocused'),ready('A')];
  assert.deepEqual(profileComparisonIds(rows,['unknown','fail','A','B','unfocused'],['unknown','fail','outside','A','B']),['A','B','unknown']);
});
test('max three; never includes unevaluated catalog entries or confirmed failures', () => {
  const rows = ['A','B','C','D'].map(id=>ready(id));
  assert.deepEqual(profileComparisonIds(rows,['A','B','C','D','E'],['A','B','C','D','E']),['A','B','C']);
  assert.deepEqual(profileComparisonIds([ready('A','violated')],['A'],['A']),[]);
  assert.deepEqual(profileComparisonIds(rows,[],['A']),[]);
  assert.deepEqual(profileComparisonIds(rows,['A'],[]),[]);
});
test('annual USD budget preserves explicit zero but not unknown or invalid', () => {
  assert.equal(annualProfileBudget(12000),'12000'); assert.equal(annualProfileBudget(0),'0');
  for(const v of [null,undefined,'','12000',-1,NaN,Infinity,true]) assert.equal(annualProfileBudget(v),'');
});
test('comparison mounts after analysis, without scholarship selection', () => {
  const dashboard=read('components/scholarships/ScholarshipDashboard.tsx'), app=read('App.tsx'), comparison=read('components/scholarships/DecisionComparison.tsx'), planner=read('components/scholarships/FinancialPlanner.tsx');
  assert.match(app,/comparisonCandidateIds=\{visibleScholarships\.map/);
  assert.match(dashboard,/hasResults && analyzedProfile && !savedOnly && <section[^>]*aria-label="Decision support tools"/);
  assert.match(dashboard,/<DecisionComparison suggestedIds=\{comparisonIds\} catalog=\{comparisonCatalog\}/);
  assert.equal(dashboard.match(/<DecisionComparison /g)?.length,1);
  for(const src of [comparison,planner]) {assert.match(src,/useState\(annualBudgetUsd\)/);assert.doesNotMatch(src,/personal_budget: budget \|\|/);}
  assert.match(app,/function clearEvaluation\(\) \{[\s\S]*?setAnalyzedProfile\(null\);[\s\S]*?setHasEvaluated\(false\);/);
});
