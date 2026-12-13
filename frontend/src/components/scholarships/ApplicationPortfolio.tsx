import { useState } from 'react';
import { planApplicationPortfolio, type PortfolioCandidate } from '../../utils/profileComparison';

/** Separate application expenses from mutually exclusive study-cost scenarios. */
export default function ApplicationPortfolio({candidates}:{candidates:Omit<PortfolioCandidate,'cost'>[]}) {
  const [budget,setBudget]=useState('');
  const [currency,setCurrency]=useState('USD');
  const [max,setMax]=useState('3');
  const [review,setReview]=useState(false);
  const [costs,setCosts]=useState<Record<string,string>>({});
  const [result,setResult]=useState<ReturnType<typeof planApplicationPortfolio>|null>(null);
  const [error,setError]=useState('');
  const update=()=>{setResult(null);setError('');};
  return <details><summary><strong>Application portfolio — optional planning</strong></summary>
    <p>Use your own application-expense estimates, in one currency. This budget is separate from tuition and living costs. No document verification, admission probability or simultaneous award assumption. The optimizer first maximizes reviewed-met choices, then total choices, then minimizes expenses. Unknown costs are excluded, not assumed zero.</p>
    <form onSubmit={e=>{e.preventDefault();update();try{if(!/^[A-Z]{3}$/.test(currency))throw new Error('Use a three-letter currency code.');setResult(planApplicationPortfolio(candidates.map(c=>({...c,cost:costs[c.id]??''})),budget,Number(max),review));}catch(err){setError(err instanceof Error?err.message:'Portfolio unavailable');}}}>
      <label>Currency <input value={currency} maxLength={3} onChange={e=>{setCurrency(e.target.value.toUpperCase());setBudget('');setCosts({});update();}}/></label>
      <label>Application-expense budget <input type="number" min="0" step="0.01" required value={budget} onChange={e=>{setBudget(e.target.value);update();}}/></label>
      <label>Maximum applications <input type="number" min="1" max="10" step="1" required value={max} onChange={e=>{setMax(e.target.value);update();}}/></label>
      <label><input type="checkbox" checked={review} onChange={e=>{setReview(e.target.checked);update();}}/> Include options needing review</label>
      {candidates.map(c=><label key={c.id}>{c.name} — {c.tier==='met'?'Reviewed requirements met':c.tier==='review'?'Needs review':'Not met'}<input disabled={c.tier==='not_met'||(c.tier==='review'&&!review)} type="number" min="0" step="0.01" placeholder="Unknown" value={costs[c.id]??''} onChange={e=>{setCosts(old=>({...old,[c.id]:e.target.value}));update();}}/></label>)}
      <button type="submit">Optimize application portfolio</button>
    </form>
    {error&&<p role="alert">{error}</p>}
    {result&&<div aria-live="polite"><p>Selected {result.ids.length} option(s), including {result.reviewedMetCount} with reviewed requirements met.</p><ul>{result.ids.map(id=><li key={id}>{candidates.find(c=>c.id===id)?.name??id}</li>)}</ul><p>Estimated expense: {currency} {result.totalCost}; remaining application budget: {currency} {result.remainingBudget}.</p>{result.excludedUnknown.length>0&&<p>Excluded because expense is unknown: {result.excludedUnknown.map(id=>candidates.find(c=>c.id===id)?.name??id).join(', ')}.</p>}<p>Planning only. The university makes all admission and award decisions.</p></div>}
  </details>;
}
