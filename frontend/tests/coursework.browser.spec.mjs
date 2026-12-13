
import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

/**
 * ScholarPath 1C.3g
 * Progressive Coursework — Browser Interaction Tests
 *
 * Test 1:
 *   Verify Coursework is hidden in the initial Profile.
 *
 * Test 2:
 *   Verify Degree History can expand, add and remove.
 *
 * Test 3:
 *   Verify a contextual Coursework CTA can:
 *   - Open My Profile
 *   - Open Coursework editing
 *   - Add a course
 *   - Submit course information for re-analysis
 *
 * IMPORTANT:
 * The third test intercepts ONLY the synthetic programme catalogue and
 * its admission response. The fixture condition is evaluated by the real
 * SWI-Prolog core locally. Live scholarship screening remains unmocked.
 * This tests UI interaction, not evidence verification for a real programme.
 * No production Knowledge Base records are modified.
 */

const baseURL =
  process.env.SCHOLARPATH_URL ??
  "http://127.0.0.1:5173";

// Bound individual UI actions; real backend response waits keep their own explicit budgets.
test.use({ actionTimeout: 10000, navigationTimeout: 30000 });
test.setTimeout(180000);

// ============================================================
// SYNTHETIC FIXTURE
// ============================================================

const fixtureId = "playwright_coursework_fixture_only";

const fixtureProgram = {
  id: fixtureId,
  program_name: "Playwright Coursework Fixture (TEST ONLY)",
  university: "Test Institution",
  country: "Germany",
  degree_level: "master",
  field: "computer_science",
  source_ids: [],
};

function fixtureEvaluation(profile) {
  // Test-only prerequisite. This is not an official policy or a released
  // programme. The backend and live scholarship catalogue are untouched.
  const course = profile.coursework?.find(row => row.course_id === "MATH101" &&
    row.subject_code === "mathematics" && row.credit_system === "ECTS" &&
    row.status === "completed");
  const actual = typeof course?.credits === "number" ? course.credits : null;
  const expression = {kind: "min", field: "credits", value: 15};
  const engine = fileURLToPath(new URL("../../prolog/core/engine.pl", import.meta.url));
  const reply = JSON.parse(execFileSync("swipl", ["-q", "-s", engine, "-g", "main", "-t", "halt"], {
    input: JSON.stringify({requirements: [{id:"fixture_credits", expr:expression}], profile:{credits:actual}}),
    encoding: "utf8", timeout: 15000,
  }));
  const check = reply.checks[0];
  return {
    overall_status: check.status,
    reasoning_engine: "swi_prolog",
    evaluation_scope: "browser_test_only_synthetic_programme",
    availability_checked: false,
    results: [{
      target_id: fixtureId,
      target_type: "admission",
      status: check.status,
      reason: "TEST ONLY: synthetic programme prerequisite evaluated by local SWI-Prolog; not an official policy.",
      evaluation_performed: true,
      reasoning_engine: "swi_prolog",
      evidence_audit: { evidence_status: "ready", fixture_only: true },
      conditions: [{field: "completed_subject_credits", operator: "minimum",
        expected: 15, actual: check.actual, status: check.status, children: []}],
    }],
  };
}

// Keep live health, verified scholarship catalogue, sources, field matching,
// staged previews and the live 10-policy screening endpoint. An empty mock
// scholarship catalogue violates the final 10-policy integrity gate.
async function installBrowserFixture(page, capturedProfiles) {
  await page.route("**/api/verified/programs", route => route.fulfill({
    status: 200, json: { programs: [fixtureProgram] },
  }));
  await page.route("**/api/verified/evaluate-profile", async route => {
    const requestBody = route.request().postDataJSON();
    if (requestBody.program_id !== fixtureId) return route.continue();
    capturedProfiles.push(requestBody);
    await route.fulfill({status: 200, json: fixtureEvaluation(requestBody.profile)});
  });
}

// ============================================================
// TEST 1 — INITIAL PROFILE
// ============================================================

test(
  "initial profile does not require coursework",
  async ({ page }) => {
    await page.goto(baseURL);

    await expect(
      page.getByText("API Connected", {
        exact: true,
      })
    ).toBeVisible();

    await expect(
      page.getByText(
        "Academic Background & Study Goals"
      )
    ).toBeVisible();

    await expect(
      page.getByText(
        "Additional coursework information"
      )
    ).toHaveCount(0);

    await expect(
      page.getByRole("button", {
        name: "Analyze My Profile",
      })
    ).toBeEnabled();
  }
);

// ============================================================
// TEST 2 — DEGREE HISTORY
// ============================================================

test(
  "degree history can expand, add and remove a record",
  async ({ page }) => {
    await page.goto(baseURL);

    await expect(
      page.getByText("API Connected", {
        exact: true,
      })
    ).toBeVisible();

    const section = page
      .locator(
        "details.sp-academic__disclosure"
      )
      .filter({
        has: page.getByText(
          "Degree history",
          {
            exact: true,
          }
        ),
      });

    await expect(
      section
    ).toHaveCount(1);

    await section
      .locator("summary")
      .click();

    await expect(
      section
    ).toHaveAttribute(
      "open",
      ""
    );

    const before = await section
      .locator(".sp-academic__record")
      .count();

    await section
      .getByRole("button", {
        name: /Add degree/i,
      })
      .click();

    await expect(
      section.locator(
        ".sp-academic__record"
      )
    ).toHaveCount(before + 1);

    await section
      .getByRole("button", {
        name: /Remove/i,
      })
      .last()
      .click();

    await expect(
      section.locator(
        ".sp-academic__record"
      )
    ).toHaveCount(before);
  }
);

// ============================================================
// TEST 3 — PROGRESSIVE COURSEWORK
//
// Test-only Prolog evaluation -> CTA -> Profile -> Form -> Re-analysis
//
// This test verifies frontend interaction and submitted data using a
// synthetic prerequisite, not official programme eligibility.
// ============================================================

test(
  "TEST FIXTURE: CTA opens coursework and re-analysis sends the entered course",
  async ({ page }) => {
    const capturedProfiles = [];

    // --------------------------------------------------------
    // STEP 1: INSTALL TEST-ONLY API FIXTURE
    // --------------------------------------------------------

    await installBrowserFixture(
      page,
      capturedProfiles
    );

    await page.goto(baseURL);

    await expect(
      page.getByText("API Connected", {
        exact: true,
      })
    ).toBeVisible();

    // Initially no Coursework section should be visible.

    await expect(
      page.getByText(
        "Additional coursework information"
      )
    ).toHaveCount(0);

    // --------------------------------------------------------
    // STEP 2: ANALYZE INITIAL PROFILE
    // --------------------------------------------------------

    await expect(page.locator('.sp-unified-shell')).toHaveAttribute('data-view', 'profile');
    const form = page.locator('#scholarpath-analysis-form');
    const degree = form.locator('#profile-degree');
    await expect(degree).toBeVisible();
    await degree.selectOption('master');
    await expect(degree).toHaveValue('master');
    const [response] = await Promise.all([
      page.waitForResponse(r => r.url().endsWith('/api/verified/screen-mvp-scholarships') && r.request().method() === 'POST', {timeout: 45000}),
      page.locator('.sp-page-heading button[form="scholarpath-analysis-form"]').click({timeout: 10000}),
    ]);
    expect(response.ok()).toBe(true);
    expect((await response.json()).final_submission_ids).toHaveLength(10);
    await expect(page.locator('.sp-unified-shell')).toHaveAttribute('data-view', 'scholarships', {timeout: 45000});
    expect(capturedProfiles.length).toBeGreaterThan(0);
    expect(capturedProfiles[0].profile.coursework ?? []).toHaveLength(0);

    // --------------------------------------------------------
    // STEP 3: SHOW RESULTS
    // --------------------------------------------------------

    await page.evaluate(() => {
      window.location.hash = "results";
    });

    const results = page.locator(
      ".results-panel"
    );

    await expect(
      results
    ).toBeVisible();

    const fixtureCard = results
      .locator(".result-item")
      .filter({
        hasText:
          fixtureProgram.program_name,
      });

    await expect(
      fixtureCard
    ).toBeVisible();
    await expect(fixtureCard.locator(".status-tag")).toHaveText("More Information Needed");

    // --------------------------------------------------------
    // STEP 4: CLICK ADD RELEVANT COURSES
    // --------------------------------------------------------

    await fixtureCard
      .getByRole("button", {
        name: /Add relevant courses/i,
      })
      .click();

    await expect(
      page.getByRole("heading", {
        name: "My Profile",
        exact: true,
      })
    ).toBeVisible();

    await expect(
      page.getByText(
        "Additional coursework information"
      )
    ).toBeVisible();

    // Confirm the edit form was opened automatically.

    await expect(
      page.getByRole("button", {
        name: /Done editing/i,
      })
    ).toBeVisible();

    // --------------------------------------------------------
    // STEP 5: ADD A COURSE
    // --------------------------------------------------------

    const addCourseButton = page.getByRole(
      "button",
      {
        // IMPORTANT:
        // Matches "Add course" and "+ Add course".
        // Do not use exact: true.
        name: /Add course/i,
      }
    );

    await expect(
      addCourseButton
    ).toBeVisible();

    await addCourseButton.click();

    // --------------------------------------------------------
    // STEP 6: FILL COURSE DETAILS
    // --------------------------------------------------------

    const courseCodeInput = page.locator(
  'input[placeholder="e.g. MATH101"]'
);

    await expect(
      courseCodeInput
    ).toBeVisible();

    await courseCodeInput.fill(
      "MATH101"
    );

    const subjectInput = page.getByRole(
      "textbox",
      {
        name: /Subject area/i,
      }
    );

    await expect(
      subjectInput
    ).toBeVisible();

    await subjectInput.fill(
      "mathematics"
    );

    const creditsInput = page.getByRole(
      "spinbutton",
      {
        name: /Credits/i,
      }
    );

    await expect(
      creditsInput
    ).toBeVisible();

    await creditsInput.fill("15");

    // --------------------------------------------------------
    // STEP 7: RE-ANALYZE PROFILE
    // --------------------------------------------------------

    const [secondScreen] = await Promise.all([
      page.waitForResponse(r => r.url().endsWith('/api/verified/screen-mvp-scholarships') && r.request().method() === 'POST', {timeout: 45000}),
      page.locator('.sp-page-heading button[form="scholarpath-analysis-form"]').click({timeout: 10000}),
    ]);
    expect(secondScreen.ok()).toBe(true);
    await expect(page.locator('.sp-unified-shell')).toHaveAttribute('data-view', 'scholarships', {timeout:45000});
    expect(capturedProfiles.length).toBeGreaterThan(1);

    // --------------------------------------------------------
    // STEP 8: VERIFY SUBMITTED DATA
    // --------------------------------------------------------

    const submitted =
      capturedProfiles.at(-1);

    expect(
      submitted
    ).toBeDefined();

    const profile = submitted.profile;

    expect(
      profile
    ).toBeDefined();

    expect(
      Array.isArray(profile.coursework)
    ).toBe(true);

    expect(
      profile.coursework
    ).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          course_id: "MATH101",
          subject_code: "mathematics",
          credit_system: "ECTS",
          credits: 15,
          status: "completed",
        }),
      ])
    );

    // The updated synthetic prerequisite must be satisfied by real Prolog;
    // this does not certify any production programme policy.
    await page.evaluate(() => { window.location.hash = 'results'; });
    await expect(fixtureCard).toBeVisible();
    await expect(fixtureCard.locator(".status-tag")).toHaveText("Requirements Satisfied");
    await expect(fixtureCard.getByRole('button', {name:/Add relevant courses/i})).toHaveCount(0);
  }
);
