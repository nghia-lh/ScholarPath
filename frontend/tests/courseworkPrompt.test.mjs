
/**
 * ScholarPath 1C.3f — frontend coursework prompt behavior.
 * Run from frontend/: node --test tests/courseworkPrompt.test.mjs
 * Uses Node's test runner + the existing TypeScript dev dependency.
 * No changes to production source or Knowledge Base.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import ts from 'typescript';

const root = resolve(import.meta.dirname ?? new URL('.', import.meta.url).pathname, '..');
const helperPath = resolve(root, 'src/utils/courseworkPrompt.ts');
const appPath = resolve(root, 'src/App.tsx');
const academicPath = resolve(root, 'src/components/AcademicBackground.tsx');
const dashboardPath = resolve(root, 'src/components/scholarships/ScholarshipDashboard.tsx');

if (!existsSync(helperPath)) {
  throw new Error(`Missing ${helperPath}. Apply 1C.3d before running these tests.`);
}
const helperText = readFileSync(helperPath, 'utf8');
const js = ts.transpileModule(helperText, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
    verbatimModuleSyntax: true,
  },
  fileName: 'courseworkPrompt.ts',
}).outputText;
const { hasVerifiedCourseworkGap } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

const missing = { field: 'completed_subject_credits', status: 'unknown', actual: null, children: [] };
const ready = (conditions = [missing]) => ({
  evaluationPerformed: true,
  evidenceAudit: { evidence_status: 'ready' },
  conditions,
});

// Unit-level coverage for the same helper consumed by both results presentations.
test('prompts for a verified, evaluated coursework requirement with missing actual', () => {
  assert.equal(hasVerifiedCourseworkGap(ready()), true);
});

test('does not prompt before evaluation', () => {
  assert.equal(hasVerifiedCourseworkGap({ ...ready(), evaluationPerformed: false }), false);
});

test('does not prompt when evidence is not ready or omitted', () => {
  for (const evidenceAudit of [undefined, { evidence_status: 'incomplete' }, { evidence_status: 'blocked' }]) {
    assert.equal(hasVerifiedCourseworkGap({ ...ready(), evidenceAudit }), false);
  }
});

test('does not prompt for unrelated unknown requirement', () => {
  assert.equal(hasVerifiedCourseworkGap(ready([{ field: 'ielts', status: 'unknown', actual: null }])), false);
});

test('does not prompt for known numeric coursework actual or a decided requirement', () => {
  for (const condition of [
    { ...missing, actual: 0 },
    { ...missing, actual: 6 },
    { ...missing, status: 'satisfied', actual: 15 },
    { ...missing, status: 'violated', actual: 6 },
  ]) {
    assert.equal(hasVerifiedCourseworkGap(ready([condition])), false);
  }
});

test('finds missing prerequisite nested under logical groups', () => {
  const tree = [{ field: 'all', status: 'unknown', children: [{ field: 'any', status: 'unknown', children: [missing] }] }];
  assert.equal(hasVerifiedCourseworkGap(ready(tree)), true);
});

test('does not prompt on empty conditions', () => {
  assert.equal(hasVerifiedCourseworkGap(ready([])), false);
});

// Static wiring checks. These do not replace a real browser-click test.
test('CTA appears in both general results and scholarship detail source', () => {
  const app = readFileSync(appPath, 'utf8');
  const dashboard = readFileSync(dashboardPath, 'utf8');
  assert.match(app, /hasVerifiedCourseworkGap\(item\)/);
  assert.match(app, /onClick=\{onAddCoursework\}/);
  assert.match(dashboard, /hasVerifiedCourseworkGap\(assessment\)/);
  assert.match(dashboard, /onClick=\{onAddCoursework\}/);
});

test('profile has navigation focus token and conditional coursework section', () => {
  const app = readFileSync(appPath, 'utf8');
  const academic = readFileSync(academicPath, 'utf8');
  assert.match(app, /courseworkFocusToken=\{courseworkFocusToken\}/);
  assert.match(app, /onAddCoursework=\{openRelevantCourses\}/);
  assert.match(academic, /courseworkFocusToken/);
  // Current UI keeps an explicitly requested editing session visible.
  assert.match(academic, /const showCoursework\s*=\s*courseworkRequested\s*\|\|\s*courseworkSessionOpen\s*\|\|\s*editingCoursework\s*\|\|\s*courseworkFocusToken > 0/);
  assert.match(academic, /showCoursework\s*&&/);
  assert.match(academic, /setEditingCoursework\(true\)/);
});

test('does not ask for courses in a resolved or irrelevant Prolog branch', () => {
  for (const status of ['satisfied','violated']) {
    assert.equal(hasVerifiedCourseworkGap({...ready(),status}),false);
    assert.equal(hasVerifiedCourseworkGap(ready([{field:'rule_group',operator:'any',status,children:[missing]}])),false);
  }
  assert.equal(hasVerifiedCourseworkGap(ready([{field:'rule_group',operator:'conditional',status:'satisfied',applicability:'not_applicable',children:[missing]}])),false);
  assert.equal(hasVerifiedCourseworkGap(ready([{field:'rule_group',operator:'conditional',status:'unknown',applicability:'unknown',children:[{field:'degree_level',status:'unknown'},missing]}])),false);
  assert.equal(hasVerifiedCourseworkGap(ready([{field:'rule_group',operator:'conditional',status:'unknown',applicability:'applies',children:[{field:'degree_level',status:'satisfied'},missing]}])),true);
});
