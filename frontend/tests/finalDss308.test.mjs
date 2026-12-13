import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/profileComparison.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {scopedReleasedRoutes,publishedTuitionInput,reviewedFundingOptions,publishedFundingAmount,planApplicationPortfolio}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('released routes exclude references and wrong degree, fees preserve currency',()=>{
 const route={code:'a',degree:'bachelor',scope:'candidate_only',funding_guaranteed:false,scholarship_ids:['a','b','c']};
 assert.deepEqual(scopedReleasedRoutes([route,{...route,code:'b',degree:'phd'}],'bachelor',['a','b'],['a','c']).map(r=>r.scholarship_ids),[['a']]);
 const ref={amount:58940,currency:'AUD',period:'annual',cycle:'2027',fee_category:'international',source_id:'s',source_url:'https://example.edu'};
 assert.equal(publishedTuitionInput(ref,'AUD'),'58940');assert.equal(publishedTuitionInput(ref,'USD'),'');assert.equal(publishedTuitionInput({...ref,source_id:''},'AUD'),'');
});
test('Bristol and Scientia alternatives preserve route, currency and one award',()=>{
 const br={policy_scope:'2027',source_ids:['s'],review_status:'verified_components_not_exhaustive',award_options:[{option_id:'u',route:'undergraduate',fixed_tuition_contribution:{amount:6500,currency:'GBP',frequency:'annual'}},{option_id:'p',route:'postgraduate',fixed_tuition_contribution:{amount:13000,currency:'GBP',frequency:'once'}}]};
 const opts=reviewedFundingOptions('bristol_think_big_scholarship','master_coursework',br);assert.deepEqual(opts.map(o=>o.id),['p']);assert.equal(publishedFundingAmount(opts[0],'GBP','37300'),'13000');assert.equal(publishedFundingAmount(opts[0],'AUD','37300'),'');
 const unsw={...br,review_status:'verified_funding_terms_variant_depends_on_award_offer',award_options:[{option_id:'full_tuition',tuition:{coverage:'full_waiver',percent:100}},{option_id:'annual_20000_aud',fixed_tuition_contribution:{amount:20000,currency:'AUD',frequency:'annual'}}]};
 const a=reviewedFundingOptions('unsw_international_scientia_coursework','master_coursework',unsw);assert.equal(a.length,2);assert.equal(publishedFundingAmount(a[0],'AUD','50000'),'50000.00');assert.equal(publishedFundingAmount(a[1],'AUD','50000'),'20000');
});
test('portfolio uses known costs, never includes failures, prefers met, exact cents',()=>{
 const c=(id,tier,cost)=>({id,name:id,tier,cost});
 const rows=[c('a','met','10.01'),c('b','met','10.00'),c('c','review','0'),c('d','not_met','0'),c('e','met','')];
 assert.deepEqual(planApplicationPortfolio(rows,'20.01',3,true),{ids:['a','b','c'],reviewedMetCount:2,totalCost:'20.01',remainingBudget:'0.00',excludedUnknown:['e']});
 assert.deepEqual(planApplicationPortfolio(rows,'10',3,true).ids,['b','c']);assert.deepEqual(planApplicationPortfolio(rows,'10',3,false).ids,['b']);
 assert.throws(()=>planApplicationPortfolio([...rows,rows[0]],'10',3,true));assert.throws(()=>planApplicationPortfolio(rows,'',3,true));
});
test('UI uses published reference only via explicit matching-currency action and distinct released catalog',()=>{
 const panel=read('components/scholarships/ProgrammeDecisionPanel.tsx'),comp=read('components/scholarships/DecisionComparison.tsx'),dash=read('components/scholarships/ScholarshipDashboard.tsx');
 assert.match(panel,/catalog=\{releasedCatalog\}/);assert.match(comp,/publishedTuitionInput\(ref,currency\)/);assert.match(dash,/scholarships\.filter\(item=>focusSet\.has\(item\.id\)\)/);assert.match(dash,/<ApplicationPortfolio/);
});
test('2027 GUPRS annual stipend and Maastricht annual package use reviewed terms, not entire 13/25 month total',()=>{
 const rows=JSON.parse(readFileSync(new URL('../../data/verified/scholarships.json',import.meta.url),'utf8'));
 const get=id=>rows.find(r=>r.id===id).funding_details;
 const g=reviewedFundingOptions('griffith_guprs','phd',get('griffith_guprs'));
 assert.equal(g.length,1);assert.equal(g[0].component,'living');assert.equal(publishedFundingAmount(g[0],'AUD','100'),'38500');assert.equal(publishedFundingAmount(g[0],'EUR','100'),'');
 const m=reviewedFundingOptions('maastricht_nl_high_potential_scholarship','master_coursework',get('maastricht_nl_high_potential_scholarship'));
 assert.equal(m.length,1);assert.equal(m[0].livingAmount,18600);assert.equal(publishedFundingAmount(m[0],'AUD','25500'),'');assert.equal(publishedFundingAmount(m[0],'EUR','25500'),'25500.00');
 assert.equal(reviewedFundingOptions('maastricht_nl_high_potential_scholarship','bachelor',get('maastricht_nl_high_potential_scholarship')).length,0);
 assert.match(read('components/scholarships/DecisionComparison.tsx'),/component_amounts:componentsFor\(o\)/);
});
