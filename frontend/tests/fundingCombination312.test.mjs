import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/profileComparison.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {reviewedProgrammeCombination,reviewedCombinationPayload}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const rows=JSON.parse(readFileSync(new URL('../../data/verified/scholarships.json',import.meta.url),'utf8'));
const metadata=new Map(rows.map(r=>[r.id,r.funding_details]));
const g={code:'6001',degree:'phd',scope:'candidate_only',funding_guaranteed:false,scholarship_ids:['griffith_guiprs','griffith_guprs']};
const u={code:'unsw_mit',degree:'master_coursework',scope:'candidate_only',funding_guaranteed:false,scholarship_ids:['unsw_international_student_award','unsw_international_scientia_coursework']};
test('combination requires both in-scope routes and reviewed matching metadata',()=>{
 assert.equal(reviewedProgrammeCombination(g,metadata),'griffith_2027');assert.equal(reviewedProgrammeCombination(u,metadata),'unsw_2027');
 assert.equal(reviewedProgrammeCombination({...g,scholarship_ids:['griffith_guiprs']},metadata),undefined);
 assert.equal(reviewedProgrammeCombination({...u,code:'unsw_cs',degree:'bachelor'},metadata),undefined);
 assert.equal(reviewedProgrammeCombination(u,new Map()),undefined);
 assert.equal(reviewedProgrammeCombination({...g,funding_guaranteed:true},metadata),undefined);
});
test('pair scenarios are prospective, scoped and exact; no frontend residual calculation',()=>{
 const a=reviewedCombinationPayload('griffith_2027','AUD','45000',true);
 assert.equal(a.griffith_standard_cycle,'2027');assert.deepEqual(a.funding.map(x=>[x.id,x.component,x.amount,x.status]),[['griffith_guiprs','tuition','45000','prospective'],['griffith_guprs','living','38500','prospective']]);
 const b=reviewedCombinationPayload('unsw_2027','AUD','63000.03',true);
 assert.equal(b.unsw_isa_cycle,'2027');assert.deepEqual(b.funding.map(x=>x.amount),['20000','12600.01']);
 for(const [currency,tuition,confirmed] of [['USD','63000',true],['AUD','20000',true],['AUD','63000',false],['AUD','',true]]) assert.equal(reviewedCombinationPayload('unsw_2027',currency,tuition,confirmed),undefined);
});
test('comparison clears scenario flags and does not reuse a historical tuition reference for the combined option',()=>{
 const comp=read('components/scholarships/DecisionComparison.tsx'),panel=read('components/scholarships/ProgrammeDecisionPanel.tsx');
 assert.match(comp,/useTuitionPolicy:false, fundingOptionId:undefined, feeReferenceAccepted:false, combinationConfirmed:false/);
 assert.match(comp,/!catalogById.has\(o.catalogId\)/);assert.match(comp,/\.\.\.\(pairFor\(o\) \?\?/);
 assert.match(panel,/tuitionReference:r.tuition_reference\?\.cycle==='2027'\?r.tuition_reference:undefined/);
});
