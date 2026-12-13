import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const read=p=>readFileSync(new URL(`../src/${p}`,import.meta.url),'utf8');
const js=ts.transpileModule(read('utils/readinessPresentation.ts'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {hasDeclaredEntryMet}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('Maastricht declared admission is recognized, not inferred from scores',()=>{
 assert.equal(hasDeclaredEntryMet([{field:'has_maastricht_2027_met_specific_programme_admission_requirements',actual:true,status:'satisfied'}]),true);
 assert.equal(hasDeclaredEntryMet([{field:'has_maastricht_2027_met_specific_programme_admission_requirements',actual:null,status:'unknown'}]),false);
});
test('partial reports are not blocked by absent totals and the new metadata is displayed',()=>{
 const form=read('App.tsx'); const validation=form.slice(form.indexOf('function getQualificationError('),form.indexOf('function getLegacyIelts('));
 assert.doesNotMatch(validation,/remove the empty (certificate|test)/);
 assert.match(validation,/item\.score\.trim\(\) && item\.exam === "SAT"/);
 const panel=read('components/scholarships/AcademicReadiness.tsx');
 assert.match(panel,/derived_language_facts/); assert.match(panel,/derived_secondary_entry_route/); assert.match(panel,/programme_entry_review/);
 assert.match(read('components/scholarships/ProfileWhatIf.tsx'),/scenario_profile_context_conflicts/);
});
