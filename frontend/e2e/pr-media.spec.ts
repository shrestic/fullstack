// PR media template: <frontend>/e2e/pr-media.spec.ts
// For the PR's "Screenshots and video" section: at mobile, tablet and desktop width, a screenshot
// of each changed screen and one video of the whole run. Not part of the E2E layer: it runs only
// with
//   PR_MEDIA=1 npx playwright test pr-media
// Screenshots: test-results/pr-media/<screen>-<width>.png. Videos: test-results/*-<width>/video.webm.
// Never commit them: /open-pr uploads them to the pull request (`gh pr create --attach`).
// Set SCREENS to the screens the branch changed, and add the flow a reviewer should watch.
import { test, expect } from "./fixtures";

const SCREENS = [{ name: "home", path: "/" }];

test("PR media", async ({ page }, testInfo) => {
	for (const screen of SCREENS) {
		await page.goto(screen.path);
		await expect(page.locator("body")).toBeVisible();
		await page.screenshot({
			path: `test-results/pr-media/${screen.name}-${testInfo.project.name}.png`,
			fullPage: true,
		});
	}
	// The main flow of this PR, step by step, asserting what the user sees at each step.
});
