import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=file=>readFileSync(new URL(file,import.meta.url),'utf8');
const load=async file=>import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(read(file),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
const {INLINE_FIELDS,inlineFieldFor,answerValue,rootProgress,EXTRA_DEMOS}=await load('../src/utils/guidedEligibility.ts');
const {discoveryDegreeLevels,scholarshipDegreeMatches,scholarshipCountryMatches}=await load('../src/utils/opportunityFilters.ts');
const catalog=JSON.parse(read('../../data/verified/scholarships.json'));
const app=read('../src/App.tsx');
const fields=(node)=>Array.isArray(node)?node.flatMap(fields):node&&typeof node==='object'?[...(typeof node.expected==='boolean'&&node.field?[node.field]:[]),...Object.values(node).flatMap(fields)]:[];
test('inline allowlist maps only boolean rule facts from the selected award to the existing applicant fields',()=>{
 for(const [id,mappings] of Object.entries(INLINE_FIELDS)){
  const ruleFields=fields(catalog.find(s=>s.id===id).eligibility_rules);
  for(const [field,key] of Object.entries(mappings)){
   assert.ok(ruleFields.includes(field),`${id}/${field}`);
   assert.ok(app.includes(`profile.${key}`),key);
   assert.ok(app.includes(`${key}: ""`),key);
   assert.equal(inlineFieldFor(id,field),key);
  }
 }
 assert.equal(inlineFieldFor('monash_international_merit_undergraduate','is_unsw_international_student'),undefined);
 assert.equal(inlineFieldFor('maastricht_nl_high_potential_scholarship','has_maastricht_2027_ambassador_commitment'),undefined);
 assert.equal(inlineFieldFor('__proto__','constructor'),undefined);
 assert.equal(answerValue(true),'yes');assert.equal(answerValue(false),'no');for(const v of [null,undefined,'yes','false',0])assert.equal(answerValue(v),'');
});
test('progress uses Prolog check/group statuses and never treats failed OR alternatives as failed mandatory checks',()=>{
 const nodes=[{status:'satisfied'},{status:'satisfied',operator:'any',children:[{status:'violated'},{status:'satisfied'}]},{status:'unknown'},{status:'violated'}];
 assert.deepEqual(rootProgress(nodes),{total:4,met:2,unknown:1,failed:1});
 assert.deepEqual(rootProgress([{operator:'all',status:'unknown',children:nodes}]),rootProgress(nodes));
 assert.deepEqual(rootProgress([]),{total:0,met:0,unknown:0,failed:0});
});
test('degree discovery separates coursework and research without dropping evaluated rows',()=>{
 const released=catalog.filter(s=>s.verification?.eligibility_automation_ready);
 assert.equal(released.length,10);
 const ids=degree=>released.filter(s=>scholarshipDegreeMatches(s,degree)&&scholarshipCountryMatches(s,['Australia'])).map(s=>s.id).sort();
 assert.equal(ids('bachelor').length,6);assert.equal(ids('master').length,5);
 assert.deepEqual(ids('research_master'),['griffith_guiprs','griffith_guprs']);assert.deepEqual(ids('phd'),ids('research_master'));
 for(const s of released)assert.ok(discoveryDegreeLevels(s).length);
 assert.match(app,/profile.target_degree_level === "master" \? "master_coursework"/);
 assert.match(app,/screenFocusedScholarships\(scholarshipApplicant\)/);
});
test('demo facts reuse accepted policy fixtures without asserting a verdict',()=>{
 assert.equal(EXTRA_DEMOS.coursework.target_degree_level,'master');assert.equal(EXTRA_DEMOS.research.target_degree_level,'research_master');
 for(const [kind,demo] of Object.entries(EXTRA_DEMOS)) {const id=kind==='coursework'?'unsw_international_scientia_coursework':'griffith_guiprs';for(const key of Object.values(INLINE_FIELDS[id]))assert.ok(Object.hasOwn(demo,key),key);assert.equal(Object.hasOwn(demo,'status'),false);}
});
test('inline changes reuse exact existing profile analysis and invalidate stale results',()=>{
 assert.match(app,/const profile = profileForAnalysis;/);assert.match(app,/await analyzeProfile\(undefined, next\)/);assert.match(app,/if \(!result\?\.evaluationPerformed \|\| result.reasoningEngine !== "swi_prolog"/);
 const guided=read('../src/components/scholarships/GuidedEligibility.tsx');assert.match(guided,/Unsaved answers/);assert.match(guided,/Re-evaluate with Prolog/);assert.match(guided,/renderEditor=\{editor\}/);assert.match(guided,/typeof row.expected !== "boolean"/);
});
