# e2e-suite checklist

From Playwright's best practices (`https://playwright.dev/docs/best-practices`, read
2026-11-23). **Lint** says whether `scripts/e2e_lint.py` checks the item; the rest are read
by hand. Examples give Playwright Test first, then pytest-playwright.

| Id | Item | Lint |
|---|---|---|
| E2E-1 | Locate elements the way a user finds them: role and name, label, text, then a test id. No XPath, no CSS tied to classes or DOM position. Narrow with chaining and `filter(has_text=...)`, not `nth-child` | XPath and `:nth-child` are findings; other CSS locators are hints |
| E2E-2 | Web-first assertions that retry: `await expect(locator).toBeVisible()` / `expect(locator).to_be_visible()`. Never assert on `isVisible()`, `textContent()` or `count()` results, which return at once | yes |
| E2E-3 | No fixed waits (`waitForTimeout`, `wait_for_timeout`, `time.sleep`, `setTimeout`) and no `networkidle`: wait for the element or state the user waits for | yes |
| E2E-4 | Each test is isolated: its own browser context, its own data with unique names, no dependence on another test or on run order, safe to run in parallel | no |
| E2E-5 | State a test doesn't test is set up outside the UI: API calls, fixtures, a setup project or saved storage state for sign-in | no |
| E2E-6 | One behaviour per test, and the test name states it (`signed-out user is sent to the sign-in page`) | no |
| E2E-7 | Text from the UI contract (the spec's, or the plan's when there is no spec) is asserted word for word, quoted from it, not paraphrased | no |
| E2E-8 | No `force: true` / `force=True`: it skips the actionability checks a real user hits | yes |
| E2E-9 | No secrets in code: passwords and tokens come from environment variables | literal passwords |
| E2E-10 | Every Playwright call is awaited (TypeScript); with ESLint, turn on `@typescript-eslint/no-floating-promises` | unawaited `expect(...)` and `page.goto/click/fill/press/reload/goBack` lines |
| E2E-11 | Failures leave evidence: trace on the first retry (`trace: 'on-first-retry'`, or `--tracing retain-on-failure`), screenshot on failure; retries only on CI | no |
| E2E-12 | Test only what you control: third-party sites and services are stubbed with `page.route` / `route.fulfill`. A page object or helper only when the same steps repeat in three or more tests | no |

## Notes

- **Test data:** create what a test needs in the test or its fixture, with a unique suffix,
  and leave shared seed data unchanged. Tests that change data can't share a record.
- **Flaky tests** are fixed, not retried: find the race (an assertion that doesn't retry, a
  fixed wait, shared data) and remove it.
- **A test for a bug** is written against the expected behaviour, fails on the current
  code, and passes once the fix lands. Its name states the behaviour, not the bug number.
- **Browsers:** run across browsers with one project per browser when the app supports
  them; install only the browsers the suite runs (`npx playwright install chromium
  --with-deps`).
