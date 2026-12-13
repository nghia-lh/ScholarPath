import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const js=ts.transpileModule(readFileSync(new URL('../src/utils/profileComparison.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {validWhatIfComparisonRow:valid}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const a={scholarship_id:'a',scope:'released_published_initial_eligibility_NOT_award_selection',availability_checked:false,award_selection_guaranteed:false,reasoning_engine:'swi_prolog',baseline_prolog_status:'unknown',scenario_prolog_status:'satisfied',baseline_conditions:[{}],scenario_conditions:[{}],eligibility_changed:true};
const b={...a,comparison_performed:false,eligibility_changed:false,reasoning_engine:'mixed',baseline_prolog_status:null,baseline_conditions:[],baseline_scope_exclusion:'out_of_reviewed_application_cycle_scope'};
test('What-if keeps scope exclusions distinct from Prolog unknown, and rejects forged or counted exclusions',()=>{assert(valid(a,'a'));assert(valid(b,'a'));assert(valid({...b,reasoning_engine:'not_evaluated',scenario_prolog_status:null,scenario_conditions:[],scenario_scope_exclusion:b.baseline_scope_exclusion},'a'));for(const patch of [{eligibility_changed:true},{baseline_prolog_status:'unknown'},{baseline_scope_exclusion:'missing_required_policy_scope'},{reasoning_engine:'swi_prolog'},{baseline_conditions:[{}]}])assert(!valid({...b,...patch},'a'));});
