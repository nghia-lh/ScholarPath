import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const load=async p=>import(`data:text/javascript;base64,${Buffer.from(ts.transpileModule(read(p),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64')}`);
const {observedCreditLabel}=await load('utils/readinessPresentation.ts');
const {academicThresholdMargins}=await load('utils/profileComparison.ts');
test('partial credit is explained as a lower bound even when Prolog resolved the rule',()=>{
 for(const status of ['unknown','satisfied','violated']) assert.equal(observedCreditLabel({status,actual_is_lower_bound:true,observed_lower_bound:6,actual:status==='unknown'?null:6}),'At least 6 (declared subtotal; exact total unknown)');
 assert.equal(observedCreditLabel({actual_is_lower_bound:true,observed_lower_bound:0}),'At least 0 (declared subtotal; exact total unknown)');
 assert.equal(observedCreditLabel({actual:6}),undefined);
 assert.match(observedCreditLabel({actual_is_lower_bound:true,observed_lower_bound:'6'}),/unavailable/);
 const tree=read('components/EligibilityTree.tsx');assert.match(tree,/observedCreditLabel\(condition\)/);assert.match(tree,/observedCreditLabel\(row\)/);
});
test('a lower bound cannot become an exact academic sensitivity margin',()=>{
 const row={field:'gpa',operator:'minimum',status:'satisfied',source_ids:['synthetic'],actual:7,expected:6};
 assert.equal(academicThresholdMargins([row]).length,1);
 assert.deepEqual(academicThresholdMargins([{...row,actual_is_lower_bound:true,observed_lower_bound:7}]),[]);
});
test('comparison presents exact intervals and boundary ties without calculating a verdict',()=>{
 const text=read('components/scholarships/DecisionComparison.tsx');
 assert.match(text,/continuous_sensitivity_current_awards/);assert.match(text,/continuous_sensitivity_hypothetical_prospective/);assert.match(text,/Continuous weight sensitivity/);assert.match(text,/Sensitivity boundaries/);assert.match(text,/Joint rank/);
});
