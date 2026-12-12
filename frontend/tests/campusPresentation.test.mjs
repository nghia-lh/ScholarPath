import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const code = ts.transpileModule(read('../src/utils/campusMedia.ts'), {compilerOptions: {module: ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const { campusMedia, resolveCampus } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));
test('all ten released scholarships resolve to six correct institutions', () => {
  const records = JSON.parse(read('../../data/verified/scholarships.json'));
  const expected = {monash_international_merit_undergraduate:'monash', griffith_vice_chancellor_international:'griffith', unsw_international_student_award:'unsw', deakin_international_excellence:'deakin', unsw_international_scientia_coursework:'unsw', griffith_international_academic_merit:'griffith', bristol_think_big_scholarship:'bristol', maastricht_nl_high_potential_scholarship:'maastricht', griffith_guiprs:'griffith', griffith_guprs:'griffith'};
  for(const [id,key] of Object.entries(expected)) assert.equal(resolveCampus(records.find(r=>r.id===id))?.key,key,id);
});
test('institution lookup is exact, no fabricated school images for unmapped or ambiguous providers', () => {
  assert.equal(resolveCampus({provider:'DAAD'}),undefined);
  assert.equal(resolveCampus({university:'Unrelated university',provider:'Monash University'}),undefined);
  assert.equal(resolveCampus({provider:'Monash University partner'}),undefined);
  assert.equal(resolveCampus({provider:' National University of Singapore '})?.key,'nus');
  assert.equal(resolveCampus({provider:'University of Melbourne'})?.key,'melbourne');
  assert.equal(resolveCampus({provider:'University of Oxford'})?.key,'oxford');
});
test('local photo manifest agrees with UI and each file has visible attribution metadata', () => {
  assert.deepEqual(campusMedia,JSON.parse(read('../public/campus/manifest.json')));
  for(const c of campusMedia){assert.match(c.source,/^https:\/\/commons\.wikimedia\.org\/wiki\/File:/);assert.match(c.original,/^https:\/\/upload\.wikimedia\.org\//);assert.ok(c.author&&c.licenseUrl);}
});
test('card and detail share institution resolver; hero remounts on selection; no remote image request', () => {
  const d=read('../src/components/scholarships/ScholarshipDashboard.tsx'), v=read('../src/components/scholarships/CampusVisual.tsx');
  assert.match(d,/<CampusVisual key=\{s.id\} institution=\{s\}/);
  assert.match(d,/<CampusVisual key=\{selected.id\} institution=\{selected\} hero/);
  assert.match(v,/onError=\{\(\) => setFailed\(true\)\}/);
  assert.match(v,/campus\/\$\{campus.key\}\.jpg/);
  assert.match(d,/statusFor\(assessment\)/);
  assert.match(d,/ProfileWhatIf/);assert.match(d,/DecisionComparison/);assert.match(d,/FinancialPlanner/);
});
