import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const src=readFileSync(new URL('../src/utils/profileComparison.ts',import.meta.url),'utf8');
const js=ts.transpileModule(src,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {profileScenario,composeProfileScenario}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('research what-if adds a hypothetical output without modifying baseline or asserting eligibility',()=>{
  const profile={degree_level:'phd',research_papers:[],gpa:3,gpa_scale:4};
  const edit={field:'research_publication',value:'new',skills:{publication_title:'Hypothetical study',publication_status:'submitted'}};
  const out=composeProfileScenario(profile,[edit,{field:'gpa',value:'3.5',skills:{}}]);
  assert.deepEqual(out.research_papers,[{title:'Hypothetical study',status:'submitted'}]);assert.deepEqual(profile.research_papers,[]);assert.equal(out.gpa,3.5);
  assert.throws(()=>profileScenario({...profile,degree_level:'bachelor'},edit.field,edit.value,edit.skills));
  assert.throws(()=>profileScenario({...profile,research_papers:null},edit.field,edit.value,edit.skills));
});
test('existing publication status changes only the selected hypothetical record',()=>{
 const profile={degree_level:'research_master',research_papers:[{title:'A',status:'submitted',doi:'10.1234/a'},{title:'B',status:'accepted'}]};
 const out=profileScenario(profile,'research_publication','0',{publication_status:'published'});
 assert.equal(out.research_papers[0].status,'published');assert.equal(out.research_papers[0].doi,'10.1234/a');assert.equal(profile.research_papers[0].status,'submitted');assert.deepEqual(out.research_papers[1],profile.research_papers[1]);
 assert.throws(()=>profileScenario(profile,'research_publication','new',{publication_status:'published',publication_title:' a '}));
 assert.throws(()=>profileScenario(profile,'research_publication','0',{publication_status:'guaranteed'}));
});
