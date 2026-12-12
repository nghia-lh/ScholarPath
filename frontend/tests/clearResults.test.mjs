import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read = file => readFileSync(new URL(file,import.meta.url),'utf8');
const app=read('../src/App.tsx'), dashboard=read('../src/components/scholarships/ScholarshipDashboard.tsx');
const catalog=JSON.parse(read('../../data/verified/scholarships.json'));
const filters=ts.transpileModule(read('../src/utils/opportunityFilters.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {scholarshipDegreeMatches,scholarshipCountryMatches}=await import('data:text/javascript;base64,'+Buffer.from(filters).toString('base64'));
test('profile scope filters known degree and country without removing original outcomes',()=>{
  assert.match(dashboard,/if \(profileScope && !candidateSet.has\(s.id\)\) return false/);
  assert.match(dashboard,/candidateSet.has\(result.id\)/);
  assert.match(dashboard,/setShowAllEvaluated\(true\)/);
  assert.match(dashboard,/ids=\{focusedScholarshipIds\}/);
  const bachelor=catalog.filter(s=>scholarshipDegreeMatches(s,'bachelor')&&scholarshipCountryMatches(s,['Australia']));
  assert.ok(bachelor.some(s=>s.id==='monash_international_merit_undergraduate'));
  assert.ok(!bachelor.some(s=>['griffith_guiprs','griffith_guprs','maastricht_nl_high_potential_scholarship','bristol_think_big_scholarship'].includes(s.id)));
});
test('demo populates every recorded Monash condition, with no verdict hardcoded',()=>{
  const monash=catalog.find(s=>s.id==='monash_international_merit_undergraduate');
  const fixture=app.slice(app.indexOf('setProfile(monashDemo ?'),app.indexOf('} : { ...SAMPLE_PROFILE });'));
  assert.equal(monash.eligibility_rules.length,11);
  for(const rule of monash.eligibility_rules){
    if(rule.field==='degree_level'){assert.match(fixture,/target_degree_level: "bachelor"/);continue;}
    if(rule.field==='is_full_time_study'){assert.match(fixture,/study_mode: "full_time"/);continue;}
    assert.ok(fixture.includes(`${rule.field}: "${rule.expected?'yes':'no'}"`),rule.field);
  }
  assert.doesNotMatch(fixture,/status:|eligible:|reasoning_engine:/);
  assert.match(app,/window.confirm\("Load a fictional Monash test profile/);
});
test('status display fails closed without actual SWI-Prolog and ready evidence',()=>{
  const start=dashboard.indexOf('function statusFor('), end=dashboard.indexOf('// ======================================================\n// STATUS BADGE',start);
  const code=ts.transpileModule(dashboard.slice(start,end)+'\nexport {statusFor};',{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
  return import('data:text/javascript;base64,'+Buffer.from(code).toString('base64')).then(({statusFor})=>{
    const row={status:'satisfied',evaluationPerformed:true,reasoningEngine:'swi_prolog',evidenceAudit:{evidence_status:'ready'}};
    assert.equal(statusFor(row).tone,'success');assert.equal(statusFor({...row,status:'unknown'}).tone,'warning');assert.equal(statusFor({...row,status:'violated'}).tone,'danger');
    for(const patch of [{reasoningEngine:'python'},{evaluationPerformed:false},{evidenceAudit:{evidence_status:'unknown'}},{error:'error'},{geographyUncertain:true}])assert.notEqual(statusFor({...row,...patch}).tone,'success');
  });
});
