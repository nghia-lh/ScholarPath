import { test, expect } from '@playwright/test';

// Live smoke test. Start Batch 295 backend and Vite before running this file.
// No route mocking, no fake eligibility, no external scholarship requests.
const baseURL = process.env.SCHOLARPATH_URL ?? 'http://127.0.0.1:5173';
const backend = 'http://127.0.0.1:8000';
test.use({ viewport: { width: 1440, height: 1000 } });
// Bound individual UI actions; real backend response waits keep their own explicit budgets.
test.use({ actionTimeout: 10000, navigationTimeout: 30000 });
test.setTimeout(180000);

test('profile-first live SWI-Prolog screening, programme discovery and invalidation', async ({page, request}) => {
  const health = await request.get(`${backend}/api/health`);
  expect(health.ok()).toBeTruthy();
  expect((await health.json()).prolog_available).toBe(true);
  await page.goto(baseURL);
  const form = page.locator('#scholarpath-analysis-form');
  const analyze = page.getByRole('button', { name: 'Analyze My Profile', exact: true }).first();
  await expect(analyze).toBeEnabled({ timeout: 30000 });
  await form.getByLabel('Nationality', { exact: true }).fill('Vietnam');
  await form.locator('#profile-degree').selectOption('phd');
  await form.locator('input[placeholder="Enter GPA"]').fill('3.5');
  const gpaDetails = form.locator('#profile-gpa-details');
  await gpaDetails.locator(':scope > summary').click();
  await gpaDetails.getByRole('combobox',{name:'Education level of your GPA',exact:true}).selectOption('university');
  await gpaDetails.getByRole('combobox',{name:'University study completed',exact:true}).selectOption('full_time_year');
  await gpaDetails.getByLabel('Minimum passing grade (optional)',{exact:true}).fill('2');
  await form.getByLabel('Annual Budget (USD)', { exact: true }).fill('15000');
  const screening = page.waitForResponse(r => r.url().endsWith('/api/verified/screen-mvp-scholarships') && r.request().method() === 'POST', { timeout: 120000 });
  await analyze.click();
  const response = await screening;
  expect(response.ok()).toBeTruthy();
  const submittedGpa = response.request().postDataJSON().profile;
  expect(submittedGpa.gpa).toBe(3.5);
  expect(submittedGpa.gpa_scale).toBe('4.0');
  expect(submittedGpa.gpa_minimum_passing_grade).toBe(2);
  expect(submittedGpa.gpa_qualification_type).toBe('tertiary');
  const payload = await response.json();
  expect(payload.final_submission_ids).toHaveLength(10);
  const ids = new Set(payload.final_submission_ids);
  expect(payload.results.filter(r => ids.has(r.target_id) && r.evaluation_performed && r.reasoning_engine === 'swi_prolog' && r.evidence_audit?.evidence_status === 'ready')).toHaveLength(10);
  expect(payload.results.filter(r => !ids.has(r.target_id) && r.status === 'unknown' && !r.evaluation_performed)).toHaveLength(5);
  await expect(page.getByText('Scholarship eligibility — SWI-Prolog screening', {exact:true})).toBeVisible({timeout:120000});
  await expect(page.locator('article.spd-card')).toHaveCount(2);
  await page.getByRole('button',{name:'All 10 evaluated',exact:true}).click();
  await expect(page.locator('article.spd-card')).toHaveCount(10);
  const reference = page.locator('details.spd-reference-controls').filter({has:page.getByText('Reference catalog (optional)',{exact:true})});
  await expect(reference.getByRole('button',{name:'Full catalog',exact:true})).toBeHidden();
  await reference.locator(':scope > summary').click();
  await reference.getByRole('button',{name:'Full catalog',exact:true}).click();
  await expect(page.locator('article.spd-card')).toHaveCount(54);
  // Check the full live catalog, not just the legacy 25-record primary scope.
  const catalogResponse = await request.get(`${backend}/api/verified/scholarships?scope=all`);
  expect(catalogResponse.ok()).toBeTruthy();
  const fullCatalog = await catalogResponse.json();
  expect(fullCatalog.total).toBe(54);
  expect(new Set(fullCatalog.scholarships.map(s=>s.id)).size).toBe(54);
  expect((await page.locator('article.spd-card h2').allTextContents()).map(s=>s.trim()).sort()).toEqual(fullCatalog.scholarships.map(s=>s.name||s.id).sort());
  await expect(page.getByText('Reference only — no released eligibility result.',{exact:true})).toHaveCount(44);
  await page.getByRole('button',{name:'All 10 evaluated',exact:true}).click();
  await expect(page.locator('article.spd-card')).toHaveCount(10);
  const tools = page.getByRole('region',{name:'Decision support tools'});
  await expect(tools).toBeVisible();
  await tools.getByRole('button',{name:/Compare & rank/}).click();
  await expect(tools.locator('[aria-label="Profile-based comparison"]')).toBeVisible();
  const whatIfToggle = tools.getByRole('button', {name:'↗ What-if Test profile changes', exact:true});
  const whatIfPanel = tools.locator('details[aria-label="Profile-wide What-if"]');
  await expect(whatIfToggle).toHaveCount(1);
  await whatIfToggle.click();
  await expect(whatIfToggle).toHaveAttribute('aria-pressed', 'true');
  await expect(whatIfPanel).toBeVisible();
  await whatIfToggle.click();
  await expect(whatIfToggle).toHaveAttribute('aria-pressed', 'false');
  await expect(whatIfPanel).toBeHidden();
  const firstCard = page.locator('article.spd-card').first();
  await expect(firstCard.getByRole('link', {name:/Open official scholarship website/})).toHaveAttribute('href', /^https:\/\//);
  await firstCard.getByRole('button', {name:/View details for/}).click();
  await expect(page.locator('aside[aria-label^="Details for "]')).toBeVisible();
  const cardCampus = await firstCard.locator('[data-campus]').getAttribute('data-campus');
  expect(cardCampus).not.toBe('unmapped');
  await expect(page.locator('.sp-campus--hero')).toHaveAttribute('data-campus', cardCampus);
  if (process.env.SCHOLARPATH_REQUIRE_CAMPUS_PHOTOS === '1') {
    await expect.poll(async()=>page.locator('.sp-campus--hero img').evaluate(img=>img.complete&&img.naturalWidth>0).catch(()=>false)).toBe(true);
  }
  const other = page.locator('article.spd-card').filter({has: page.locator(`[data-campus]:not([data-campus="${cardCampus}"])`)}).first();
  const otherCampus = await other.locator('[data-campus]').getAttribute('data-campus');
  await other.getByRole('button', {name:/View details for/}).click();
  await expect(page.locator('.sp-campus--hero')).toHaveAttribute('data-campus', otherCampus);
  if (process.env.SCHOLARPATH_REQUIRE_CAMPUS_PHOTOS === '1') {
    await expect.poll(async()=>page.locator('.sp-campus--hero img').evaluate(img=>img.complete&&img.naturalWidth>0).catch(()=>false)).toBe(true);
  }

  await page.getByRole('button', {name:'Close details',exact:true}).click();
  await page.getByRole('button', {name:/Explore matched programmes/}).click();
  await expect(page.getByRole('region', {name:'Profile-based programme decisions'})).toBeVisible();
  await page.getByRole('button', {name:'Edit profile / re-analyze',exact:true}).click();
  await form.locator('input[placeholder="Enter GPA"]').fill('3.6');
  // Direct hash navigation also must not resurrect a previous analyzed snapshot.
  await page.evaluate(() => {window.location.hash = '#scholarships';});
  await expect(page.locator('.sp-unified-shell')).toHaveAttribute('data-view','profile');
  await expect(page.getByText('Scholarship eligibility — SWI-Prolog screening', {exact:true})).not.toBeVisible();
});

// Batch 296: general information is visible first; policy questions remain optional.
test('compact profile hides policy declarations until requested and preserves answers', async ({page}) => {
  await page.goto(baseURL);
  const form = page.locator('#scholarpath-analysis-form');
  await expect(page.getByRole('button', {name:'Analyze My Profile',exact:true}).first()).toBeEnabled({timeout:30000});
  await form.locator('#profile-degree').selectOption('bachelor');
  await expect(form.locator('input[placeholder="Enter GPA"]')).toBeVisible();
  const gpaDetails = form.locator('#profile-gpa-details');
  const level = gpaDetails.getByRole('combobox',{name:'Education level of your GPA',exact:true});
  const study = gpaDetails.getByRole('combobox',{name:'University study completed',exact:true});
  await expect(level).toBeHidden();
  await gpaDetails.locator(':scope > summary').click();
  await level.selectOption('university');
  await expect(study).toHaveValue('');
  await study.selectOption('other');
  await level.selectOption('secondary');
  await expect(study).toHaveCount(0);
  await level.selectOption('university');
  await expect(study).toHaveValue('');
  await expect(gpaDetails.getByText(/The Griffith Merit table/)).toHaveCount(0);
  await gpaDetails.locator(':scope > summary').click();
  const optional = form.locator('#profile-policy-questions');
  const group = optional.locator('#policy-monash');
  const fact = group.getByRole('combobox', {name:'Monash Merit: International student status', exact:true});
  await expect(optional).toBeVisible();
  await expect(fact).toBeHidden();
  await optional.locator(':scope > summary').click();
  await expect(group).toBeVisible();
  await expect(fact).toBeHidden();
  await group.locator(':scope > summary').click();
  await fact.selectOption('yes');
  await group.locator(':scope > summary').click();
  await expect(fact).toBeHidden();
  await group.locator(':scope > summary').click();
  await expect(fact).toHaveValue('yes');
});

// Live positive -> missing -> failed test. The UI must not assign these outcomes.
test('fictional Monash demo changes actual Prolog outcomes when offer is edited', async ({page}) => {
  await page.goto(baseURL);
  const form = page.locator('#scholarpath-analysis-form');
  const analyze = page.getByRole('button',{name:'Analyze My Profile',exact:true}).first();
  await expect(analyze).toBeEnabled({timeout:30000});
  await form.locator('.sp-demo-tools > summary').click();
  page.once('dialog',d=>d.accept());
  await page.getByRole('button',{name:'Load Monash demo profile',exact:true}).click();
  const id = 'monash_international_merit_undergraduate';
  const card = page.locator('article.spd-card').filter({has:page.getByRole('button',{name:'View details for Monash International Merit Scholarship',exact:true})});
  async function run(expected, label) {
    const response = page.waitForResponse(r=>r.url().endsWith('/api/verified/screen-mvp-scholarships') && r.request().method()==='POST',{timeout:120000});
    await analyze.click();
    const data=await (await response).json();
    const row=data.results.find(r=>r.target_id===id);
    expect(row.reasoning_engine).toBe('swi_prolog');
    expect(row.evaluation_performed).toBe(true);
    expect(row.status).toBe(expected);
    await expect(card.locator('.spd-badge')).toContainText(label,{timeout:120000});
  }
  await run('eligible','Requirements met');
  // A scoped hypothetical offer must change the Prolog result, not the live card.
  const tools = page.getByRole('region',{name:'Decision support tools'});
  await tools.getByRole('button',{name:'↗ What-if Test profile changes',exact:true}).click();
  const simulation = tools.locator('details[aria-label="Profile-wide What-if"]');
  await expect(simulation).toBeVisible();
  await expect(simulation).toHaveAttribute('open', '');
  await simulation.getByRole('combobox',{name:'Change profile fact',exact:true}).selectOption('admission_offer');
  await simulation.getByRole('combobox',{name:'Reviewed offer fact',exact:true}).selectOption('has_monash_merit_unconditional_offer');
  await simulation.getByRole('combobox',{name:'Hypothetical offer status',exact:true}).selectOption('false');
  const hypothetical = page.waitForResponse(r=>r.url().endsWith('/api/verified/final-mvp-what-if')&&r.request().method()==='POST',{timeout:120000});
  await simulation.getByRole('button',{name:'Run profile What-if',exact:true}).click();
  const result = await hypothetical; expect(result.ok()).toBeTruthy();
  const proof = (await result.json()).results.find(r=>r.scholarship_id===id);
  expect(proof.reasoning_engine).toBe('swi_prolog');expect(proof.baseline_prolog_status).toBe('satisfied');expect(proof.scenario_prolog_status).toBe('violated');
  await expect(simulation.getByText('Monash International Merit Scholarship: Requirements met → Requirements not met',{exact:true})).toBeVisible({timeout:120000});
  await expect(card.locator('.spd-badge')).toContainText('Requirements met');
  await tools.getByRole('button',{name:'↗ What-if Test profile changes',exact:true}).click();
  // The detail panel defaults to the selected award, with catalog-only fields hidden.
  await card.getByRole('button',{name:/View details for/}).click();
  const detail = page.locator('aside[aria-label^="Details for "]');
  const detailSimulation = detail.locator('details[aria-label="Prolog what-if simulation"]');
  await detailSimulation.locator(':scope > summary').click();
  const changeField = detailSimulation.getByRole('combobox',{name:'Change field',exact:true});
  await expect(changeField.locator('option')).toHaveCount(3);
  const comparisonScope = detailSimulation.getByRole('combobox',{name:'Comparison scope',exact:true});
  await expect(comparisonScope).toBeHidden();
  await detailSimulation.getByText('Advanced scope — reference previews',{exact:true}).click();
  await comparisonScope.selectOption('catalog');
  await expect(changeField.locator('option')).toHaveCount(11);
  await changeField.selectOption('has_deferred_graduate_offer');
  await comparisonScope.selectOption('selected');
  await expect(changeField).toHaveValue('is_full_time_study');
  await expect(changeField.locator('option')).toHaveCount(3);
  await detail.getByRole('button',{name:'Close details',exact:true}).click();
  // Saved is an ID list, not a stored eligibility verdict or discovery filter.
  await card.getByRole('button',{name:'Save scholarship',exact:true}).click();
  await page.locator('.spd-search input').fill('no-match-for-this-search');
  await expect(card).toHaveCount(0);
  await page.getByRole('navigation',{name:'Main sections'}).getByRole('button',{name:'Saved',exact:true}).click();
  await expect(card.locator('.spd-badge')).toContainText('Requirements met');
  await page.getByRole('navigation',{name:'Main sections'}).getByRole('button',{name:'Explore Scholarships',exact:true}).click();
  await expect(card).toBeVisible();
  for(const [answer,status,label] of [['','unknown','More information needed'],['no','ineligible','Requirements not met']]) {
    await card.getByRole('button',{name:/View details for/}).click();
    const panel = page.locator('aside[aria-label^="Details for "]');
    const offer=panel.getByLabel('Answer: Unconditional Monash course offer',{exact:true});
    await expect(offer).toBeVisible();
    await offer.selectOption(answer);
    await expect(panel.getByText(/Unsaved answers/)).toBeVisible();
    const pending = page.waitForResponse(r=>r.url().endsWith('/api/verified/screen-mvp-scholarships') && r.request().method()==='POST',{timeout:120000});
    await panel.getByRole('button',{name:'Re-evaluate with Prolog',exact:true}).click();
    const data=await (await pending).json();
    const row=data.results.find(r=>r.target_id===id);
    expect(row.reasoning_engine).toBe('swi_prolog');
    expect(row.evaluation_performed).toBe(true);
    expect(row.status).toBe(status);
    await expect(card.locator('.spd-badge')).toContainText(label,{timeout:120000});
    await expect(page.locator('.sp-unified-shell')).toHaveAttribute('data-view','scholarships');
    await page.getByRole('navigation',{name:'Main sections'}).getByRole('button',{name:'Saved',exact:true}).click();
    await expect(card.locator('.spd-badge')).toContainText(label);
    await page.getByRole('navigation',{name:'Main sections'}).getByRole('button',{name:'Explore Scholarships',exact:true}).click();
  }
});

for (const scenario of [
  {button:'Coursework · UNSW Scientia', id:'unsw_international_scientia_coursework', degree:'master'},
  {button:'Research · Griffith GUIPRS', id:'griffith_guiprs', degree:'research_master'},
]) {
  test(`fictional ${scenario.degree} profile uses the real released policy`,async({page})=>{
    await page.goto(baseURL);
    const form=page.locator('#scholarpath-analysis-form');
    const analyze=page.getByRole('button',{name:'Analyze My Profile',exact:true}).first();
    await expect(analyze).toBeEnabled({timeout:30000});
    await form.locator('.sp-demo-tools > summary').click();
    page.once('dialog',dialog=>dialog.accept());
    await form.getByRole('button',{name:scenario.button,exact:true}).click();
    await expect(form.locator('#profile-degree')).toHaveValue(scenario.degree);
    const pending=page.waitForResponse(r=>r.url().endsWith('/api/verified/screen-mvp-scholarships')&&r.request().method()==='POST',{timeout:120000});
    await analyze.click();
    const response=await pending;expect(response.ok()).toBeTruthy();
    const row=(await response.json()).results.find(r=>r.target_id===scenario.id);
    expect(row.reasoning_engine).toBe('swi_prolog');expect(row.evaluation_performed).toBe(true);expect(row.status).toBe('eligible');
    await expect(page.locator('.spd-card').filter({hasText:scenario.id==='griffith_guiprs'?'GUIPRS':'UNSW International Scientia'}).locator('.spd-badge')).toContainText('Requirements met',{timeout:120000});
  });
}
