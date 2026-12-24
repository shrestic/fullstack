// Layer 4 template: <frontend>/e2e/global-teardown.ts
// Removes the throwaway Postgres container that scripts/e2e_backend.py started.
import { execFileSync } from "node:child_process";

export default function globalTeardown(): void {
	try {
		execFileSync(
			"docker",
			["rm", "-f", process.env["E2E_DB_CONTAINER"] ?? "e2e-postgres"],
			{
				stdio: "ignore",
			}
		);
	} catch {
		// already gone
	}
}
