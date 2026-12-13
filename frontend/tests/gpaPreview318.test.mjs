import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const js=ts.transpileModule(readFileSync(new URL('../src/utils/gpaPreview.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {proportionalGpaPreview}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('proportional preview works for all supported scales without a pass mark',()=>{
  assert.equal(proportionalGpaPreview('3.4','4').toFixed(2),'5.95');
  assert.equal(proportionalGpaPreview('8.5','10').toFixed(2),'5.95');
  assert.equal(proportionalGpaPreview('85','100').toFixed(2),'5.95');
  assert.equal(proportionalGpaPreview('6','7'),6);
  assert.equal(proportionalGpaPreview('0','4'),0);
});
test('blank, invalid and out-of-range input is not converted',()=>{
  for(const [g,s] of [['','4'],[' ','4'],['5','4'],['-1','10'],['3',''],['3','5'],['Infinity','100'],['x','4']]) assert.equal(proportionalGpaPreview(g,s),null);
});
