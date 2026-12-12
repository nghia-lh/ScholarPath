import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read = path => readFileSync(new URL(`../src/${path}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/profileComparison.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {reviewedFieldFit,fieldAlignmentUtility,rankedProgrammeIds,suggestedProgrammeIds}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const fit=(id,programme_fit,extra={})=>({programme_id:id,programme_fit,reasoning_engine:'swi_prolog',field_source_ids:['source'],...extra});
const admission=(id,status='unknown')=>({id,status,evaluationPerformed:true,reasoningEngine:'swi_prolog',evidenceAudit:{evidence_status:'ready'}});
test('field rubric uses only source-reviewed Prolog fit, no unknown or pseudo score',()=>{
  assert.equal(fieldAlignmentUtility(fit('a','direct_match')),'100');
  assert.equal(fieldAlignmentUtility(fit('a','interdisciplinary_match')),'100');
  assert.equal(fieldAlignmentUtility(fit('a','not_matched')),'0');
  for(const row of [undefined,fit('a','unknown'),fit('a','direct_match',{reasoning_engine:'python'}),fit('a','direct_match',{field_source_ids:[]}),fit('a','direct_match',{reasoning_engine:'not_evaluated'})]) {assert.equal(reviewedFieldFit(row),'unknown');assert.equal(fieldAlignmentUtility(row),'');}
});
test('retain unknown and rejected rows for discovery, but do not auto shortlist reviewed failures',()=>{
  const rows=[admission('u'),admission('d'),admission('i'),admission('n'),admission('f','violated')];
  const evidence=[fit('d','direct_match'),fit('i','interdisciplinary_match'),fit('n','not_matched'),fit('f','direct_match'),fit('outside','direct_match')];
  assert.deepEqual(rankedProgrammeIds(rows,evidence),['d','f','i','u','n']);
  assert.deepEqual(suggestedProgrammeIds(rows,evidence),['d','i','u']);
});
test('programme workspace uses analyzed snapshot and reuses comparison, not a new engine',()=>{
  const app=read('App.tsx'), panel=read('components/scholarships/ProgrammeDecisionPanel.tsx'), comp=read('components/scholarships/DecisionComparison.tsx');
  assert.match(app,/setAnalyzedProgrammeRows\(discovery\.rows\.filter/);
  assert.match(app,/function clearEvaluation\(\) \{[\s\S]*?setAnalyzedProgrammeRows\(\[\]\)/);
  assert.match(app,/view === "programs" && hasEvaluated && analyzedProfile && <ProgrammeDecisionPanel/);
  assert.match(panel,/link\.guaranteed !== false/);
  assert.match(panel,/selected && nus\?\.selected_programme_id === id/);
  assert.match(panel,/<DecisionComparison programmeMode suggestedIds=\{suggested\}/);
  assert.match(comp,/const awardId = choice\?\.fundingId \?\? ""/);
  assert.match(app,/<DestinationPreferences availableCountries=\{availableCountries\}/);
});
