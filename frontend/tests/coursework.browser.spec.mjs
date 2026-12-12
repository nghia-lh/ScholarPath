
import { test, expect } from "@playwright/test";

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
 * The third test uses a mocked API response.
 * It does not represent a real verified scholarship.
 * It does not evaluate eligibility through SWI-Prolog.
 * No production Knowledge Base records are modified.
 */

const baseURL =
  process.env.SCHOLARPATH_URL ??
  "http://127.0.0.1:5173";

test.setTimeout(60000);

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

function fixtureEvaluation() {
  return {
    overall_status: "unknown",
    reasoning_engine: "test_fixture_not_prolog",
    evaluation_scope: "browser_test_only",
    availability_checked: false,

    results: [
      {
        target_id: fixtureId,
        target_type: "admission",
        status: "unknown",

        reason:
          "Synthetic prerequisite for browser interaction testing.",

        evaluation_performed: true,
        reasoning_engine: "test_fixture_not_prolog",

        evidence_audit: {
          evidence_status: "ready",
        },

        conditions: [
          {
            field: "completed_subject_credits",
            operator: "minimum",
            expected: 15,
            actual: null,
            status: "unknown",
            children: [],
          },
        ],
      },
    ],
  };
}

// ============================================================
// INSTALL API MOCKS
// ============================================================

async function installBrowserFixture(
  page,
  capturedProfiles
) {
  await page.route(
    "**/api/health",
    async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "ok",
        }),
      });
    }
  );

  await page.route(
    "**/api/verified/programs",
    async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          programs: [fixtureProgram],
        }),
      });
    }
  );

  await page.route(
    "**/api/verified/scholarships",
    async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          scholarships: [],
        }),
      });
    }
  );

  await page.route(
    "**/api/verified/sources",
    async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          sources: [],
        }),
      });
    }
  );

  await page.route(
    "**/api/academic-fields",
    async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          fields: [
            {
              id: "computer_science",
              name: "Computer Science",
              discovery_terms: [],
            },
          ],
        }),
      });
    }
  );

  await page.route(
    "**/api/verified/evaluate-profile",
    async (route) => {
      const requestBody =
        route.request().postDataJSON();

      capturedProfiles.push(requestBody);

      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(
          fixtureEvaluation()
        ),
      });
    }
  );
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
// Mocked evaluation -> CTA -> Profile -> Form -> Re-analysis
//
// This test verifies frontend interaction and submitted data.
// It does NOT test Prolog's eligibility decisions.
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

    await page
      .getByRole("button", {
        name: "Analyze My Profile",
      })
      .click();

    await expect
      .poll(
        () => capturedProfiles.length,
        {
          timeout: 15000,
        }
      )
      .toBeGreaterThan(0);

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

    await page
      .getByRole("button", {
        name: "Analyze My Profile",
      })
      .click();

    await expect
      .poll(
        () => capturedProfiles.length,
        {
          timeout: 15000,
        }
      )
      .toBeGreaterThan(1);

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

    // This assertion checks data submission only.
    // The mocked API does not prove real Prolog reasoning.
  }
);
