// Layer 4: Playwright E2E against the real backend on a throwaway Postgres.
// `pnpm run e2e` (Docker running) starts everything the tests need; ports and the DB container
// come from a hash of this checkout's path, so parallel checkouts never collide.
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

type BackendLocation =
	| { kind: "folder"; path: string } // monorepo: a folder in this checkout, relative to here
	| { kind: "repo"; name: string } // split repos: the backend repo's folder name
	| { kind: "none" }; // frontend only: mocked API (page.route), or a real one via E2E_BACKEND_URL

const BACKEND: BackendLocation = { kind: "folder", path: "../backend" };
const FRONTEND_DIRECTORY = path.dirname(fileURLToPath(import.meta.url));

function runGit(cwd: string, ...args: string[]): string {
	return execFileSync("git", ["-C", cwd, ...args], { encoding: "utf8" }).trim();
}

// Split repos can't use `../<repo>`: worktrees (Orca, Claude Code) live elsewhere. So: the backend
// worktree on this checkout's branch, else the repo next to the main checkout.
function findBackendRepoDirectory(repoName: string): string {
	const commonGitDirectory = runGit(
		FRONTEND_DIRECTORY,
		"rev-parse",
		"--path-format=absolute",
		"--git-common-dir"
	);
	const mainBackendDirectory = path.join(
		path.dirname(path.dirname(commonGitDirectory)),
		repoName
	);
	const branch = runGit(FRONTEND_DIRECTORY, "branch", "--show-current");
	if (!branch) return mainBackendDirectory;
	const worktreeEntries = runGit(
		mainBackendDirectory,
		"worktree",
		"list",
		"--porcelain"
	).split("\n\n");
	const sameBranchEntry = worktreeEntries.find((entry) =>
		entry.split("\n").includes(`branch refs/heads/${branch}`)
	);
	return (
		sameBranchEntry?.match(/^worktree (.+)$/m)?.[1] ?? mainBackendDirectory
	);
}

// E2E_BACKEND_DIR wins: a split backend repo's scripts/run_frontend_e2e.py passes its own checkout.
function findBackendDirectory(): string | null {
	const backendDirectoryFromEnv = process.env["E2E_BACKEND_DIR"];
	if (backendDirectoryFromEnv) return path.resolve(backendDirectoryFromEnv);
	if (BACKEND.kind === "folder")
		return path.join(FRONTEND_DIRECTORY, BACKEND.path);
	if (BACKEND.kind === "repo") return findBackendRepoDirectory(BACKEND.name);
	return null;
}

const BACKEND_DIRECTORY = findBackendDirectory();
// Each checkout gets its own ports and container, so E2E in parallel worktrees doesn't collide
// (with each other or with a dev server). Deterministic, not random: every Playwright worker
// re-reads this file. Keep the ranges clear of the dev stack's ports and below 49152 (Windows
// reserves dynamic ports there).
const PORT_OFFSET =
	createHash("sha256")
		.update(`${FRONTEND_DIRECTORY}\n${BACKEND_DIRECTORY ?? ""}`)
		.digest()
		.readUInt32BE(0) % 400;
const BACKEND_PORT = 18_001 + PORT_OFFSET;
const FRONTEND_PORT = 18_501 + PORT_OFFSET;
const FRONTEND_URL = `http://localhost:${FRONTEND_PORT}`;

const isCI = !!process.env["CI"];
// Read by e2e/fixtures.ts, and with a backend by scripts/e2e_backend.py (webServer inherits
// process.env) and e2e/global-teardown.ts. Frontend only: E2E_BACKEND_URL is the real API, or
// unset with a mocked one; drop the two DB lines.
process.env["E2E_DB_CONTAINER"] ??= `fullstack-e2e-postgres-${PORT_OFFSET}`;
process.env["E2E_DB_PORT"] ??= String(15_432 + PORT_OFFSET);
if (BACKEND_DIRECTORY !== null)
	process.env["E2E_BACKEND_URL"] ??= `http://localhost:${BACKEND_PORT}`;

const backendServers =
	BACKEND_DIRECTORY === null
		? []
		: [
				{
					// Backend on a throwaway, migrated Postgres.
					command: `uv run python scripts/e2e_backend.py ${BACKEND_PORT}`,
					cwd: BACKEND_DIRECTORY,
					url: `${process.env["E2E_BACKEND_URL"]}/api/v1/health/`,
					reuseExistingServer: false,
					timeout: 120_000,
				},
			];

// PR media (e2e/pr-media.spec.ts): screenshots and a video at three widths, only with
// PR_MEDIA=1, so the E2E layer never runs it.
const PR_MEDIA_DEVICES = {
	mobile: devices["Pixel 7"],
	tablet: devices["Galaxy Tab S4"],
	desktop: {
		...devices["Desktop Chrome"],
		viewport: { width: 1440, height: 900 },
	},
};
const prMediaProjects = process.env["PR_MEDIA"]
	? Object.entries(PR_MEDIA_DEVICES).map(([name, device]) => ({
			name,
			testMatch: /pr-media\.spec\.ts/,
			use: { ...device, video: "on" as const },
		}))
	: [];

export default defineConfig({
	testDir: "./e2e",
	// Frontend only: drop this line and global-teardown.ts.
	globalTeardown: "./e2e/global-teardown.ts",
	fullyParallel: true,
	forbidOnly: isCI,
	retries: isCI ? 1 : 0, // retries hide flakiness locally; fix the test instead
	reporter: [["list"], ["junit", { outputFile: "test-results/junit.xml" }]],
	use: {
		baseURL: FRONTEND_URL,
		trace: "retain-on-failure",
		screenshot: "only-on-failure",
		video: "retain-on-failure",
	},
	projects: [
		{
			name: "chromium",
			testIgnore: /pr-media\.spec\.ts/,
			use: { ...devices["Desktop Chrome"] },
		},
		...prMediaProjects,
	],
	// Never reuse a running server: a backend on that port writes into whatever database it uses,
	// and a dev server there may be another checkout's, so tests would pass on other code.
	webServer: [
		...backendServers,
		{
			// The frontend must call the backend under test: point its API base URL variable at it.
			command: `pnpm run build && pnpm exec vite preview --port ${FRONTEND_PORT} --strictPort`,
			url: FRONTEND_URL,
			// The production build, served by vite preview, which proxies /api to the backend under test.
			env: process.env["E2E_BACKEND_URL"]
				? { API_PROXY_TARGET: process.env["E2E_BACKEND_URL"] }
				: {},
			reuseExistingServer: false,
			timeout: 120_000,
		},
	],
});
