import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/gpaStudyBasis.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {officialGpaQualification,GPA_STUDY_OPTIONS}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('university level alone never asserts the reviewed tertiary reference basis',()=>{
 for(const input of ['', 'other', null, undefined, true, 'unknown', 'tertiary']) assert.equal(officialGpaQualification('university',input),null);
 for(const input of ['', null, 'master','bachelor','tertiary',true]) assert.equal(officialGpaQualification(input,'completed_degree'),null);
 assert.equal(officialGpaQualification('secondary','full_time_year'),'secondary');
});
test('only explicit recognised completed degree or full-time graded year prepares tertiary fact',()=>{
 assert.equal(officialGpaQualification('university','completed_degree'),'tertiary');
 assert.equal(officialGpaQualification('university','full_time_year'),'tertiary');
 assert.deepEqual(GPA_STUDY_OPTIONS.map(x=>x.value),['completed_degree','full_time_year','other']);
});
test('profile uses simple education labels; detailed Griffith scope stays in award and reuses analyzed facts',()=>{
 const app=read('App.tsx'),ref=read('components/ScholarshipGpaReference.tsx'),dashboard=read('components/scholarships/ScholarshipDashboard.tsx');
 const section=app.slice(app.indexOf('id="profile-gpa-details"'),app.indexOf('</details>',app.indexOf('id="profile-gpa-details"')));
 assert.match(section,/College \/ University/);assert.match(section,/High school/);
 assert.doesNotMatch(section,/Griffith|Qualification for GPA reference/);
 assert.match(section,/profile\.gpa_education_level === "university"/);
 assert.match(app,/gpa_qualification_type: officialGpaQualification\(profile\.gpa_education_level, profile\.gpa_study_completed\)/);
 assert.match(app,/key === "gpa_education_level" && value !== previous\.gpa_education_level \? \{ gpa_study_completed: "" as const \}/);
 assert.match(ref,/selected\.id === "griffith_international_academic_merit" && selected\.has_reviewed_gpa_reference/);
 assert.match(ref,/at least one year of recognised full-time graded tertiary study/);
 assert.match(dashboard,/onEditGpaDetails=\{\(\)=>onEditProfileFact\("gpa_qualification_type"\)\}/);
 assert.match(app,/gpa_qualification_type: "profile-gpa-details"/);
});
