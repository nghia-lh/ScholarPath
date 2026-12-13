import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const js=ts.transpileModule(readFileSync(new URL('../src/utils/readinessPresentation.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {previewCourse,scoreRows,hasDeclaredEntryMet}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('automatic example only for a single reviewed numeric route, never a chosen or ambiguous course',()=>{
  assert.equal(previewCourse('',[{code:'1534'}]),'1534');
  assert.equal(previewCourse('1534',[{code:'1534'}]),'');
  assert.equal(previewCourse('',[{code:'1534'},{code:'5612'}]),'');
  assert.equal(previewCourse('',[{code:'maastricht_hdt'}]),'');
  assert.equal(previewCourse('',[]),'');
});
test('score rows preserve all Prolog statuses, reports and missing values',()=>{
  const a={field:'language_report_1_score',status:'satisfied',actual:7,expected:6.5};
  const b={field:'language_report_1_writing',status:'unknown',actual:null,expected:6};
  const c={field:'language_report_2_writing',status:'violated',actual:5,expected:6};
  assert.deepEqual(scoreRows([{field:'rule_group',status:'unknown',children:[{field:'rule_group',status:'unknown',children:[a,b]},c,{field:'language_comparable_report',status:'unknown'}]}]),[a,b,c]);
});
test('independent entry declaration is recognized only from the evaluated award tree',()=>{
  assert.equal(hasDeclaredEntryMet([{field:'meets_programme_entry_requirements',actual:true,status:'satisfied'}]),true);
  assert.equal(hasDeclaredEntryMet([{field:'rule_group',status:'satisfied',children:[{field:'meets_deakin_excellence_programme_entry_requirements',actual:true,status:'satisfied'}]}]),true);
  assert.equal(hasDeclaredEntryMet([{field:'meets_programme_entry_requirements',actual:'yes',status:'unknown'}]),false);
  assert.equal(hasDeclaredEntryMet([{field:'language_report_1_score',actual:7,status:'satisfied'}]),false);
});
