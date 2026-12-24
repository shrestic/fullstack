// Import `test` and `expect` from here instead of "@playwright/test": any console error or
// 5xx response during a test fails it, even when the visible assertions pass.
import { test as base, expect, type APIRequestContext } from "@playwright/test";

// Set by playwright.config.ts, which picks the backend port per checkout.
export const API_URL = `${process.env["E2E_BACKEND_URL"] ?? ""}/api/v1`;

// Chromium reports every 4xx response as a console error; those are expected outcomes here
// (e.g. /users/me before login) and 5xx responses are caught separately below.
const EXPECTED_CLIENT_ERROR =
	/Failed to load resource: the server responded with a status of 4\d\d/;

export const test = base.extend({
	page: async ({ page }, use) => {
		const runtimeErrors: Array<string> = [];
		page.on("console", (message) => {
			if (
				message.type() === "error" &&
				!EXPECTED_CLIENT_ERROR.test(message.text())
			) {
				runtimeErrors.push(`console: ${message.text()}`);
			}
		});
		page.on("pageerror", (error) =>
			runtimeErrors.push(`uncaught: ${error.message}`)
		);
		page.on("response", (response) => {
			if (response.status() >= 500) {
				runtimeErrors.push(
					`${response.status()} ${response.request().method()} ${response.url()}`
				);
			}
		});
		await use(page);
		expect(
			runtimeErrors,
			"console errors / uncaught exceptions / 5xx responses"
		).toEqual([]);
	},
});

export { expect };

export interface TestUser {
	email: string;
	password: string;
}

/** Registers a fresh user through the real API. */
export async function registerUser(
	request: APIRequestContext,
	name: string
): Promise<TestUser> {
	const user = {
		email: `${name}-${crypto.randomUUID()}@example.com`,
		password: "E2ePassword1",
	};
	const response = await request.post(`${API_URL}/auth/register`, {
		data: { ...user, first_name: name },
	});
	expect(response.status()).toBe(201);
	return user;
}
