import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/detailWhatIfOptions.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {detailWhatIfOptions}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const options=(id,scope='selected')=>detailWhatIfOptions(id,scope).map(o=>o.value);
const common=['is_full_time_study','gpa','ielts'];
test('every released initial policy excludes reference-only scenario fields',()=>{
 const scope=JSON.parse(readFileSync(new URL('../../data/verified/mvp_scope_1c4d99.json',import.meta.url),'utf8'));
 const ids=scope.final_submission_target_10.ids;
 assert.equal(ids.length,10); for(const id of ids) assert.deepEqual(options(id),common,id);
});
test('reference scenarios are restricted to the matching award, with all fields only in explicit catalog scope',()=>{
 assert.deepEqual(options('nus_research_scholarship'),[...common,'has_nus_research_upper_honours_or_equivalent']);
 assert.deepEqual(options('nus_asean_research_scholarship'),[...common,'has_nus_asean_official_upper_honours_or_equivalent']);
 assert.deepEqual(options('oxford_clarendon_scholarship'),[...common,'has_deferred_graduate_offer','is_continuing_same_degree']);
 assert.deepEqual(options('monash_graduate_scholarship'),[...common,'meets_monash_mgs_english_proficiency']);
 assert.deepEqual(options('melbourne_graduate_research_2026_review'),[...common,'meets_melbourne_research_course_entry_requirements']);
 assert.deepEqual(options('nus_science_technology_undergraduate'),[...common,'is_transfer_applicant']);
 assert.deepEqual(options('nus_international_undergraduate'),[...common,'is_transfer_applicant','is_nus_melbourne_dvm_concurrent_route']);
 assert.equal(new Set(options('griffith_guprs','catalog')).size,11);
});
test('scope UI keeps reference records accessible, resets scenarios, and cannot silently downgrade a released assessment',()=>{
 const s=read('components/scholarships/ScholarshipDashboard.tsx');
 assert.match(s,/<details className="spd-reference-controls"[^>]*>\s*<summary>Reference catalog \(optional\)<\/summary>/);
 assert.match(s,/Advanced scope — reference previews/);
 assert.match(s,/whatIfScope === "catalog" && <p[^>]+>Active scope:/);
 assert.match(s,/scenarioOptions\.some\(option => option\.value === whatIfField\)/);
 assert.match(s,/setWhatIfScope\("selected"\);\s*setWhatIfField\("is_full_time_study"\);\s*setWhatIfValue\("true"\);\s*}, \[selectedId, analyzedProfile\]/);
 assert.match(s,/if \(whatIfScope === "selected" && focusedScholarshipIds\.includes\(selectedId\)\) \{[\s\S]*?throw new Error\([\s\S]*?\n      }\n      const response = await fetch\("http:\/\/127\.0\.0\.1:8000\/api\/verified\/staged-what-if"/);
});

// Regression: the legacy primary discovery API returns 25, not the full 54.
test('full reference catalog uses its own API response without expanding the screening or staged preview scope',()=>{
 const app=read('App.tsx');
 assert.match(app,/"\/api\/verified\/scholarships\?scope=mvp"/);
 assert.match(app,/"\/api\/verified\/scholarships\?scope=all"/);
 assert.match(app,/setFullCatalogScholarships\(records\)/);
 assert.match(app,/scholarships=\{hasEvaluated \? fullCatalogScholarships : visibleScholarships\}/);
 assert.match(app,/compareStagedScholarships\(\s*scholarshipApplicant, scholarships\.map/);
 assert.match(app,/const assessedScholarships: Assessment\[\] = scholarships\s*\.filter\(scholarship => resultById\.has\(scholarship.id\)\)/);
 assert.match(app,/primary\.every\(record => ids\.has\(record.id\)\)/);
});
