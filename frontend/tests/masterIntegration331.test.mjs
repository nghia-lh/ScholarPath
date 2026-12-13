import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const load=async p=>import(`data:text/javascript;base64,${Buffer.from(ts.transpileModule(read(p),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64')}`);
const {composeProfileScenario,conditionDeltas}=await load('utils/profileComparison.ts');
const {guidedLeaves}=await load('utils/guidedEligibility.ts');
test('combined scenarios retain original facts and reject duplicate fact types',()=>{
 const p={gpa:3,gpa_scale:4,study_mode:'part_time',is_full_time_study:false,language_certificates:[{certificate:'IELTS Academic',score:'6',listening:'6',reading:'6',writing:'6',speaking:'6',test_date:'2026-09-01'}]};
 const old=structuredClone(p), edits=[{field:'gpa',value:'3.7',skills:{}},{field:'is_full_time_study',value:'true',skills:{}},{field:'ielts',value:'7',skills:{listening:'7',reading:'7',writing:'7',speaking:'7'}}];
 const r=composeProfileScenario(p,edits);assert.equal(r.gpa,3.7);assert.equal(r.study_mode,'full_time');assert.equal(r.is_full_time_study,true);assert.equal(r.ielts,7);assert.equal(r.language_certificates[0].test_date,'2026-09-01');assert.deepEqual(p,old);assert.throws(()=>composeProfileScenario(p,[edits[0],edits[0]]));
});
test('proof changes track operand and status separately, including partial credit',()=>{
 const a={field:'gpa',operator:'minimum',status:'satisfied',actual:3.2,expected:3};
 const b={...a,actual:3.8};assert.equal(conditionDeltas([a],[b]).length,1);assert.deepEqual(conditionDeltas([a],[a]),[]);
 assert.equal(conditionDeltas([a],[{...b,field:'other'}]),null);
 const row={field:'rule_group',operator:'any',status:'satisfied',children:[a,{field:'credits',status:'unknown',actual:null,actual_is_lower_bound:true,observed_lower_bound:4}]};
 const changed={...row,children:[a,{...row.children[1],observed_lower_bound:6}]};assert.deepEqual(conditionDeltas([row],[changed]).map(r=>r.path),['1.2']);
});
test('guided edits honor resolved alternatives and conditional applicability',()=>{
 const scope={field:'scope',status:'unknown'}, obligation={field:'obligation',status:'unknown'};
 for(const operator of ['any','at_least']) assert.deepEqual(guidedLeaves({field:'rule_group',operator,status:'satisfied',children:[scope,obligation]}),[]);
 const c={field:'rule_group',operator:'conditional',status:'unknown',children:[scope,obligation]};
 for(const applicability of ['unknown','not_applicable'])assert.deepEqual(guidedLeaves({...c,applicability}),[scope]);
 assert.deepEqual(guidedLeaves({...c,applicability:'applies'}),[scope,obligation]);
 assert.match(read('components/scholarships/GuidedEligibility.tsx'),/profile_input_field === "academic_history"/);
 assert.match(read('components/scholarships/ScholarshipDashboard.tsx'),/validWhatIfComparisonRow\(data, selectedId\)/);
});
