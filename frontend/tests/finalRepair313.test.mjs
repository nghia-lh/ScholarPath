import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/profileComparison.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {reviewedFundingOptions,publishedFundingAmount,decisionScopeKey,languageReportScale}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('Monash published grant requires explicit hypothetical allocation and correct scope',()=>{
 const id='monash_international_merit_undergraduate';
 const rows=JSON.parse(readFileSync(new URL('../../data/verified/scholarships.json',import.meta.url),'utf8'));
 const meta=rows.find(r=>r.id===id).funding_details;
 const opts=reviewedFundingOptions(id,'bachelor',meta);
 assert.equal(opts.length,1);assert.equal(opts[0].component,'unspecified');assert.equal(publishedFundingAmount(opts[0],'AUD',''),'15000');assert.equal(publishedFundingAmount(opts[0],'USD',''),'');
 assert.equal(reviewedFundingOptions(id,'master_coursework',meta).length,0);
 assert.equal(reviewedFundingOptions(id,'bachelor',{...meta,source_ids:['unrelated']}).length,0);
 assert.equal(reviewedFundingOptions(id,'bachelor',{...meta,fixed_award:{...meta.fixed_award,amount:10000}}).length,0);
 assert.match(read('components/scholarships/DecisionComparison.tsx'),/Modeled grant allocation \(assumption, not a published restriction\)/);
});
test('comparison scope changes reset monetary assumptions but eligibility labels alone do not',()=>{
 const a={id:'a',eligibility:'unknown',tuitionReference:{amount:100}},b={id:'b',eligibility:'unknown'};
 const key=decisionScopeKey([a,b],'1000',true);
 assert.equal(decisionScopeKey([b,{...a,eligibility:'met'}],'1000',true),key);
 assert.notEqual(decisionScopeKey([{...a,tuitionReference:{amount:200}},b],'1000',true),key);
 assert.notEqual(decisionScopeKey([a,b],'2000',true),key);
 assert.notEqual(decisionScopeKey([a,b],'1000',false),key);
 assert.notEqual(decisionScopeKey([a],'1000',true),key);
});
test('TOEFL variants and declared dates select only consistent score scales',()=>{
 const p={certificate:'TOEFL iBT',test_date:'2026-03-01',toefl_variant:'australia_120'};
 assert.equal(languageReportScale(p).max,120);
 assert.equal(languageReportScale({...p,toefl_variant:'global'}).max,6);
 assert.equal(languageReportScale({...p,toefl_variant:'invalid'}),undefined);
 assert.equal(languageReportScale({...p,test_year:2025}),undefined);
 assert.equal(languageReportScale({...p,test_date:'2026-02-30'}),undefined);
});
