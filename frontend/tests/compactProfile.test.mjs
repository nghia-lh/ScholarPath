import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read = file => readFileSync(new URL(`../src/${file}`, import.meta.url),'utf8');
test('common profile and language precede collapsed scholarship declarations',()=>{
  const app=read('App.tsx');
  const basic=app.indexOf('id="profile-section"');
  const optional=app.indexOf('id="profile-policy-questions"',basic);
  for(const token of ['Nationality','Target Degree Level','<AcademicBackground','Annual Budget (USD)','<Qualifications']) {
    const pos=app.indexOf(token,basic); assert.ok(pos>basic&&pos<optional,token);
  }
  for(const group of ['monash','deakin','griffith-coursework','griffith-research','unsw','bristol','maastricht']) {
    const pos=app.indexOf(`id="policy-${group}"`,optional);assert.ok(pos>optional,group);
    assert.match(app.slice(pos-80,pos),/<details[^>]+/);
  }
  assert.match(app,/onInvalidCapture=\{\(event\) =>/);
});
test('review buttons navigate to an existing group and keep profile facts unchanged until edited',()=>{
  const app=read('App.tsx'), d=read('components/scholarships/ScholarshipDashboard.tsx');
  assert.match(app,/onReviewPolicy=\{\(group\) => \{[\s\S]*?setPolicyFocus\(\{ group \}\);[\s\S]*?navigate\("profile"\);/);
  assert.match(app,/if \(outer\) outer.open = true;/);
  assert.match(app,/group.open = true;/);
  assert.match(d,/assessment\?\.evaluationPerformed && !assessment\.error/);
  assert.match(d,/comparisonCandidateIds\.includes\(selected\.id\) && POLICY_GROUPS\[selected\.id\]/);
});
test('compact rule summary displays returned status and preserves full rule tree and evidence',()=>{
  const tree=read('components/EligibilityTree.tsx'), d=read('components/scholarships/ScholarshipDashboard.tsx');
  assert.match(tree,/condition\.operator === "all" && condition\.children\?\.length \? condition\.children : \[condition\]/);
  assert.match(tree,/StatusLabel status=\{normalizeStatus\(row.status\)\}/);
  assert.match(tree,/View full Prolog rule explanation &amp; evidence/);
  assert.match(d,/title="Documented eligibility conditions"\s+compact/);
  assert.match(d,/<details className="spd-note" aria-label="Application availability separate from scholarship eligibility">/);
});
