import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/profileComparison.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {profileScenario,composeProfileScenario,profileComparisonIds}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('offer what-if edits only the reviewed institution and preserves baseline',()=>{
 const p={institutional_claims:{monash_merit:{has_monash_merit_unconditional_offer:true},unsw:{has_unsw_isa_qualifying_admission_offer:true}}};
 const original=structuredClone(p);
 const q=profileScenario(p,'admission_offer','has_monash_merit_unconditional_offer',{offer_value:'false'});
 assert.equal(q.institutional_claims.monash_merit.has_monash_merit_unconditional_offer,false);
 assert.deepEqual(q.institutional_claims.unsw,p.institutional_claims.unsw);assert.deepEqual(p,original);
 assert.equal(profileScenario(q,'admission_offer','has_monash_merit_unconditional_offer',{offer_value:'unknown'}).institutional_claims.monash_merit.has_monash_merit_unconditional_offer,null);
 assert.throws(()=>profileScenario(p,'admission_offer','meets_programme_entry_requirements',{offer_value:'true'}));
 assert.throws(()=>profileScenario(p,'admission_offer','has_monash_merit_unconditional_offer',{offer_value:'1'}));
 assert.throws(()=>profileScenario({...p,institutional_claims:[]},'admission_offer','has_monash_merit_unconditional_offer',{offer_value:'true'}));
});
test('intake change invalidates the old deadline claim, explicit new offer applies after intake',()=>{
 const p={griffith_commencement_intake:'2027-T1',has_programme_offer_by_deadline:true};
 const intake={field:'griffith_intake',value:'2027-T2',skills:{}};
 const offer={field:'admission_offer',value:'has_programme_offer_by_deadline',skills:{offer_value:'false'}};
 assert.deepEqual(profileScenario(p,intake.field,intake.value),{griffith_commencement_intake:'2027-T2',has_programme_offer_by_deadline:null});
 assert.deepEqual(composeProfileScenario(p,[offer,intake]),composeProfileScenario(p,[intake,offer]));
 assert.equal(composeProfileScenario(p,[offer,intake]).has_programme_offer_by_deadline,false);
 assert.equal(p.has_programme_offer_by_deadline,true);
 assert.throws(()=>profileScenario({},offer.field,offer.value,offer.skills));
 assert.throws(()=>profileScenario(p,intake.field,'2029-T1'));
});
test('partial impossible language scores rejected without requiring all skills',()=>{
 const p={language_certificates:[{certificate:'IELTS Academic',score:'',listening:'6',test_date:'2025-01-01'}]};
 assert.throws(()=>profileScenario(p,'ielts','9'));assert.equal(profileScenario(p,'ielts','6.5').ielts,6.5);
 const t={language_certificates:[{certificate:'TOEFL iBT',score:'',listening:'10',test_date:'2025-01-01'}]};
 assert.throws(()=>profileScenario(t,'language_report','0',{score:'110'}));assert.equal(profileScenario(t,'language_report','0',{score:'90'}).language_certificates[0].score,'90');
 assert.throws(()=>profileScenario(p,'not_a_field','6.5'));
});
test('automatic shortlist excludes not executed, failed runtime, and uncertain scope; real unknown remains',()=>{
 const row={id:'real',status:'unknown',evaluationPerformed:true,reasoningEngine:'swi_prolog',evidenceAudit:{evidence_status:'ready'}};
 const rows=[row,{...row,id:'excluded',evaluationPerformed:false},{...row,id:'error',error:'timeout'},{...row,id:'uncertain',geographyUncertain:true},{...row,id:'fake',reasoningEngine:'python'}];
 assert.deepEqual(profileComparisonIds(rows,rows.map(x=>x.id),rows.map(x=>x.id)),['real']);
});
