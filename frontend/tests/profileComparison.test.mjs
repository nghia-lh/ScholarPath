import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
const read = path => readFileSync(new URL(`../src/${path}`, import.meta.url), 'utf8');
const js = ts.transpileModule(read('utils/profileComparison.ts'), {compilerOptions: {module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022}}).outputText;
const { comparisonTier, profileComparisonIds, annualProfileBudget } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const ready = (id, status = 'satisfied') => ({id, status, evaluationPerformed: true, reasoningEngine: 'swi_prolog', evidenceAudit: {evidence_status: 'ready'}});
test('only evidence-ready SWI-Prolog results are met/not met', () => {
  assert.equal(comparisonTier(ready('a')), 'met');
  assert.equal(comparisonTier(ready('a','violated')), 'not_met');
  for (const patch of [{evaluationPerformed:false},{reasoningEngine:'python'},{evidenceAudit:undefined},{geographyUncertain:true},{error:'engine failure'},{status:'unknown'},{status:'conditional'}]) assert.equal(comparisonTier({...ready('a'),...patch}),'review');
  assert.equal(comparisonTier({...ready('a'),evaluationPerformed:false,boundedInitial:{status:'eligible'}}),'review');
});
test('shortlist prefers met, then review; excludes failures and other preferences', () => {
  const rows = [ready('unknown','unknown'),ready('fail','violated'),ready('outside'),ready('A'),ready('B'),ready('unfocused'),ready('A')];
  assert.deepEqual(profileComparisonIds(rows,['unknown','fail','A','B','unfocused'],['unknown','fail','outside','A','B']),['A','B','unknown']);
});
test('max three; never includes unevaluated catalog entries or confirmed failures', () => {
  const rows = ['A','B','C','D'].map(id=>ready(id));
  assert.deepEqual(profileComparisonIds(rows,['A','B','C','D','E'],['A','B','C','D','E']),['A','B','C']);
  assert.deepEqual(profileComparisonIds([ready('A','violated')],['A'],['A']),[]);
  assert.deepEqual(profileComparisonIds(rows,[],['A']),[]);
  assert.deepEqual(profileComparisonIds(rows,['A'],[]),[]);
});
test('annual USD budget preserves explicit zero but not unknown or invalid', () => {
  assert.equal(annualProfileBudget(12000),'12000'); assert.equal(annualProfileBudget(0),'0');
  for(const v of [null,undefined,'','12000',-1,NaN,Infinity,true]) assert.equal(annualProfileBudget(v),'');
});
test('comparison mounts after analysis, without scholarship selection', () => {
  const dashboard=read('components/scholarships/ScholarshipDashboard.tsx'), app=read('App.tsx'), comparison=read('components/scholarships/DecisionComparison.tsx'), planner=read('components/scholarships/FinancialPlanner.tsx');
  assert.match(app,/comparisonCandidateIds=\{visibleScholarships\.map/);
  assert.match(dashboard,/hasResults && analyzedProfile && !savedOnly && <section[^>]*aria-label="Decision support tools"/);
  assert.match(dashboard,/<DecisionComparison suggestedIds=\{comparisonIds\} catalog=\{comparisonCatalog\}/);
  assert.equal(dashboard.match(/<DecisionComparison /g)?.length,1);
  for(const src of [comparison,planner]) {assert.match(src,/useState\(annualBudgetUsd\)/);assert.doesNotMatch(src,/personal_budget: budget \|\|/);}
  assert.match(app,/function clearEvaluation\(\) \{[\s\S]*?setAnalyzedProfile\(null\);[\s\S]*?setHasEvaluated\(false\);/);
});
test('academic sensitivity margins use only comparable sourced numeric Prolog leaves', async () => {
  const {academicThresholdMargins} = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const leaf = {field:'gpa',operator:'minimum',actual:3.2,expected:3.5,status:'violated',source_ids:['source']};
  assert.deepEqual(academicThresholdMargins([{...leaf,children:[leaf,{...leaf,field:'language_report_1_writing',actual:6,expected:6,status:'satisfied'}, {...leaf,actual:null,status:'unknown'}, {...leaf,source_ids:[]}, {...leaf,field:'secondary_entry_score',actual:7.9,expected:8.28}, {...leaf,field:'language_report_1_date'}, {...leaf,applicability:'not_applicable'}]}]).map(x=>x.difference),[-0.3,0,-0.38]);
});

test('GRE scenario preserves original report and rejects invalid or ambiguous reports', async () => {
  const {profileScenario} = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const report={exam:'GRE General',verbal:'143',quantitative:'144',analytical_writing:'3',score:'287',test_date:'2026-10-01'};
  const p={academic_tests:[report]};
  const scenario=profileScenario(p,'gre','',{verbal:'144'});
  assert.equal(scenario.academic_tests[0].score,'288');
  assert.equal(scenario.academic_tests[0].test_date,report.test_date);
  assert.equal(report.verbal,'143');
  assert.throws(()=>profileScenario(p,'gre','',{analytical_writing:'3.1'}));
  assert.throws(()=>profileScenario({academic_tests:[report,{...report}]},'gre','',{verbal:'144'}));
  assert.throws(()=>profileScenario(p,'gre','',{verbal:'143'}));
});

test('secondary scenario changes only the matching recorded qualification and preserves source', async () => {
  const {profileScenario} = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const p={academic_history:[{degree_level:'high_school',status:'completed',secondary_qualification:'vietnam_diploma',vn_grade12_all_average:'8.1',completion_date:'2025-06-01'},{degree_level:'bachelor',gpa:3.5}],programme_contexts:{monash_c2001:{secondary_entry_route:'vietnam',commencement_date:'2027-03-01'}}};
  const result=profileScenario(p,'secondary','vn_grade12_all_average',{vn_grade12_all_average:'8.28'});
  assert.equal(result.academic_history[0].vn_grade12_all_average,'8.28');assert.equal(p.academic_history[0].vn_grade12_all_average,'8.1');
  assert.deepEqual(result.academic_history[1],p.academic_history[1]);assert.deepEqual(result.programme_contexts,p.programme_contexts);
  assert.throws(()=>profileScenario(p,'secondary','ib_diploma_points',{ib_diploma_points:'28'}));
  assert.throws(()=>profileScenario(p,'secondary','vn_grade12_all_average',{vn_grade12_all_average:'11'}));
});

test('selected route review uses the matching Prolog snapshot, not a score-only verdict', async()=>{
  const {programmeNeedsReview}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const met={reasoning_engine:'swi_prolog',status:'satisfied'}, bad={...met,status:'violated'};
  const p={programme_code:'course',scholarship_id:'award',scholarship_verdict_changed:false,overall_admission_eligibility:'unknown',reviewed_english_pathways:met,academic_entry_component:met,language_score_component:bad};
  assert.equal(programmeNeedsReview(p,'course','award'),false); // accepted alternate path
  for(const r of [null,{...p,programme_code:'old'},{...p,academic_entry_component:bad},{...p,subject_prerequisite_component:bad},{...p,research_qualification_component:bad},{...p,reviewed_english_pathways:undefined},{...p,profile_context_conflicts:['degree']}]) assert.equal(programmeNeedsReview(r,'course','award'),true);
  const dash=read('components/scholarships/ScholarshipDashboard.tsx');
  assert.match(dash,/Object.entries\(programmeSelections\)/);assert.match(dash,/programmeReview\?\.key === programmeRequestKey/);assert.match(dash,/comparisonById.get\(item.id\)/);
});
test('specific degree scenario changes the selected grade only',async()=>{
  const {profileScenario}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const p={gpa:3.5,academic_history:[{degree_level:'bachelor',status:'completed',gpa:'3.2',gpa_scale:'4'},{degree_level:'master',status:'completed',gpa:'5.5',gpa_scale:'7',thesis_grade:'6',thesis_grade_scale:'7'}]};
  const q=profileScenario(p,'degree_grade','1',{grade_field:'gpa',grade_value:'6'});
  assert.equal(q.academic_history[1].gpa,'6');assert.deepEqual(q.academic_history[0],p.academic_history[0]);assert.equal(p.academic_history[1].gpa,'5.5');assert.equal(q.gpa,p.gpa);
  assert.throws(()=>profileScenario(p,'degree_grade','1',{grade_field:'gpa',grade_value:'8'}));
});
test('PTE and TOEFL hypothetical reports keep original type date and untouched reports',async()=>{
  const {profileScenario}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const p={language_certificates:[{certificate:'PTE Academic',score:'55',reading:'50',writing:'50',listening:'50',speaking:'50',test_date:'2026-01-01'},{certificate:'TOEFL iBT',score:'80',reading:'20',writing:'20',listening:'20',speaking:'20',test_date:'2025-01-01'}]};
  const q=profileScenario(p,'language_report','0',{score:'60'});assert.equal(q.language_certificates[0].score,'60');assert.deepEqual(q.language_certificates[1],p.language_certificates[1]);assert.equal(q.language_certificates[0].test_date,p.language_certificates[0].test_date);
  assert.throws(()=>profileScenario(p,'language_report','1',{score:'90'}));
  const r=profileScenario(p,'language_report','1',{score:'85',writing:'25'});assert.equal(r.language_certificates[1].writing,'25');assert.equal(p.language_certificates[1].writing,'20');
});

test('IB subject what-if preserves subject, other grades and original profile',async()=>{
  const {profileScenario}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const p={academic_history:[{degree_level:'high_school',status:'completed',secondary_qualification:'ib_diploma',ib_math_subject:'aa_sl',ib_math_grade:'3',ib_english_subject:'b_sl',ib_english_grade:'4',ib_diploma_points:'30'}]};
  const q=profileScenario(p,'secondary','ib_math_grade',{ib_math_grade:'4'});
  assert.equal(q.academic_history[0].ib_math_grade,'4');assert.equal(q.academic_history[0].ib_english_grade,'4');assert.equal(p.academic_history[0].ib_math_grade,'3');
  assert.throws(()=>profileScenario(p,'secondary','ib_english_grade',{ib_english_grade:'8'}));
  assert.throws(()=>profileScenario(p,'secondary','ib_english_grade',{ib_english_grade:'3.5'}));
  assert.throws(()=>profileScenario({academic_history:[{...p.academic_history[0],ib_english_subject:''}]},'secondary','ib_english_grade',{ib_english_grade:'4'}));
});
test('standard research route takes precedence over nonapplicable grade-only failure',async()=>{
  const {programmeNeedsReview}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const met={reasoning_engine:'swi_prolog',status:'satisfied'}, bad={...met,status:'violated'};
  const p={programme_code:'6001',scholarship_id:'griffith_guiprs',scholarship_verdict_changed:false,overall_admission_eligibility:'unknown',reviewed_english_pathways:met,research_standard_pathways:met,research_qualification_component:bad};
  assert.equal(programmeNeedsReview(p,'6001','griffith_guiprs'),false);
  assert.equal(programmeNeedsReview({...p,research_standard_pathways:bad},'6001','griffith_guiprs'),true);
});
test('published tuition requires explicit scenario scope and resets when the programme changes',()=>{
  const s=read('components/scholarships/DecisionComparison.tsx');
  assert.match(s,/disabled=\{!amount \|\| !o.feeReferenceAccepted\}/);
  assert.match(s,/fromCatalog\(id\).*feeReferenceAccepted:false/);
});

test('unexecuted academic components never promote a selected route', async()=>{
  const {programmeNeedsReview}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const met={reasoning_engine:'swi_prolog',status:'satisfied'}, unknown={reasoning_engine:'not_evaluated',status:'unknown'};
  const p={programme_code:'course',scholarship_id:'award',scholarship_verdict_changed:false,overall_admission_eligibility:'unknown',reviewed_english_pathways:met};
  assert.equal(programmeNeedsReview(p,'course','award'),true);
  assert.equal(programmeNeedsReview({...p,academic_entry_component:unknown},'course','award'),true);
  assert.equal(programmeNeedsReview({...p,academic_entry_component:met,subject_prerequisite_component:unknown},'course','award'),true);
  assert.equal(programmeNeedsReview({...p,academic_entry_component:met,academic_entry_grade_component:unknown},'course','award'),true);
  assert.equal(programmeNeedsReview({...p,academic_entry_component:met,academic_entry_grade_component:met},'course','award'),false);
  assert.equal(programmeNeedsReview({...p,academic_entry_component:unknown,research_standard_pathways:met},'course','award'),false);
});

test('Maastricht GRE control reads the actual nested UI programme and rejects conflict', async()=>{
  const {maastrichtProgrammeFact}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const name='MSc Health and Digital Transformation', field='maastricht_2027_programme';
  const p={institutional_claims:{maastricht_2027:{[field]:name}}};
  assert.equal(maastrichtProgrammeFact(p),name);
  assert.equal(maastrichtProgrammeFact({...p,[field]:'Other'}),undefined);
  assert.equal(maastrichtProgrammeFact({[field]:name,institutional_claims:{maastricht_2027:{}}}),undefined);
  assert.equal(maastrichtProgrammeFact({[field]:name}),name);
  assert.match(read('components/scholarships/ProfileWhatIf.tsx'),/maastrichtProgrammeFact\(profile\) !== "MSc Health and Digital Transformation"/);
});

test('GPA form keeps original scales and scholarship detail reuses analyzed grading facts', async () => {
  const {readFileSync}=await import('node:fs');
  const app=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
  const reference=readFileSync(new URL('../src/components/ScholarshipGpaReference.tsx',import.meta.url),'utf8');
  const dashboard=readFileSync(new URL('../src/components/scholarships/ScholarshipDashboard.tsx',import.meta.url),'utf8');
  assert.ok(app.includes('["4.0", "10.0", "100"].map((scale)'));
  assert.match(app,/function updateGpaScale[\s\S]*?gpa_scale: value,\s*gpa: "",\s*gpa_minimum_passing_grade: ""/);
  assert.ok(reference.includes('fixedScholarshipId ? initialPassMark : passMark'));
  assert.ok(reference.includes('fixedScholarshipId ? initialQualification : qualification'));
  assert.ok(reference.includes('![4, 10, 100].includes(scale)'));
  assert.ok(dashboard.includes('initialIntake={String(analyzedProfile.griffith_commencement_intake ?? "")}'));
});

test('IELTS scenario accepts a partial or omitted overall without inventing a certificate', async()=>{
  const {profileScenario}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const cert={certificate:'IELTS Academic',score:'7',listening:'7',reading:'7',writing:'7',speaking:'7',test_year:2026};
  const p={ielts:7,language_certificates:[cert]};
  const q=profileScenario(p,'ielts','',{writing:'6'});
  assert.equal(q.ielts,null);assert.equal(q.language_certificates[0].score,'');assert.equal(q.language_certificates[0].writing,'6');assert.equal(cert.score,'7');
  assert.throws(()=>profileScenario(p,'ielts','9',{writing:'6'}));
});
