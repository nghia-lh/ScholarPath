import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
const read = path => readFileSync(new URL(`../src/${path}`, import.meta.url), 'utf8');
const js = ts.transpileModule(read('utils/profileComparison.ts'), {compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {profileScenario,reviewedTuitionPolicy,tuitionScenarioAmount}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('GPA scenario preserves source profile and rejects out-of-scale GPA',()=>{
 const p={gpa:3,gpa_scale:'4.0',other:1}; assert.deepEqual(profileScenario(p,'gpa','3.8'),{...p,gpa:3.8});assert.equal(p.gpa,3);assert.throws(()=>profileScenario(p,'gpa','4.1'));assert.throws(()=>profileScenario(p,'gpa','3'));
});
test('IELTS scenario uses one existing certificate, coherent skill scores and original dates',()=>{
 const cert={certificate:'IELTS Academic',score:'6',reading:'6',writing:'6',listening:'6',speaking:'6',test_year:2026};const p={ielts:6,language_certificates:[cert]};
 const q=profileScenario(p,'ielts','6.5',{writing:'8'});assert.equal(q.ielts,6.5);assert.equal(q.language_certificates[0].writing,'8');assert.equal(q.language_certificates[0].test_year,2026);assert.equal(cert.writing,'6');assert.throws(()=>profileScenario(p,'ielts','7'));assert.throws(()=>profileScenario({},'ielts','7'));assert.throws(()=>profileScenario({...p,language_certificates:[cert,cert]},'ielts','7'));
});
test('study load remains a hypothetical fact and updates linked mode',()=>{assert.deepEqual(profileScenario({is_full_time_study:true,study_mode:'full_time'},'is_full_time_study','false'),{is_full_time_study:false,study_mode:'part_time'});});
test('published tuition percentage applies to declared tuition only, exact cents',()=>{
 const d={review_status:'verified_funding_terms_not_full_eligibility',policy_scope:'2027',source_ids:['src'],tuition:{coverage:'percentage_reduction',percent:25}};const policy=reviewedTuitionPolicy(d);assert.equal(tuitionScenarioAmount('10000',policy),'2500.00');assert.equal(tuitionScenarioAmount('10.02',policy),'2.51');assert.equal(tuitionScenarioAmount('',policy),'');assert.equal(tuitionScenarioAmount('-1',policy),'');assert.equal(reviewedTuitionPolicy({...d,award_options:[{}]}),undefined);assert.equal(reviewedTuitionPolicy({...d,source_ids:[]}),undefined);assert.equal(reviewedTuitionPolicy({...d,review_status:'unknown'}),undefined);
});
test('final scope and profile-wide simulation do not require selected scholarship',()=>{
 const app=read('App.tsx'),dashboard=read('components/scholarships/ScholarshipDashboard.tsx'),whatif=read('components/scholarships/ProfileWhatIf.tsx'),comparison=read('components/scholarships/DecisionComparison.tsx');assert.match(app,/const focusedIds = focusedScreen\.final_submission_ids/);assert.match(dashboard,/hasResults && analyzedProfile && !savedOnly && <section[^>]*aria-label="Decision support tools"/);assert.match(dashboard,/focusedScholarshipIds\.length === 10 && <div[^>]*><ProfileWhatIf/);assert.match(whatif,/final-mvp-what-if/);assert.match(whatif,/baseline: profile, scenario/);assert.match(comparison,/financialOnly \? "financial_only" : "mcdm"/);assert.match(comparison,/o\.useTuitionPolicy \? "prospective" : o\.awardStatus/);
});
