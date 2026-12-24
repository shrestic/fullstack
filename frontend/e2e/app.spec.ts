import type { Page } from "@playwright/test";
import { expect, registerUser, test, type TestUser } from "./fixtures";

async function logIn(page: Page, user: TestUser): Promise<void> {
	await page.goto("/login");
	await page.getByLabel("Email").fill(user.email);
	await page.getByLabel("Password").fill(user.password);
	await page.getByRole("button", { name: "Sign In" }).click();
	await expect(page.getByText(`Signed in as ${user.email}`)).toBeVisible();
}

test("a user logs in, manages a todo and logs out", async ({
	page,
	request,
}) => {
	const user = await registerUser(request, "Alice");

	await logIn(page, user);

	await page.getByPlaceholder("What needs to be done?").fill("Buy milk");
	await page.getByRole("button", { name: "Add Task" }).click();
	const checkbox = page.getByRole("checkbox", {
		name: 'Mark "Buy milk" as done',
	});
	await expect(checkbox).not.toBeChecked();

	await checkbox.press("Space");
	await expect(checkbox).toBeChecked();

	await page.getByRole("button", { name: 'Delete "Buy milk"' }).click();
	await expect(page.getByText("No tasks yet")).toBeVisible();

	await page.getByRole("button", { name: "Log out" }).click();
	await expect(page.getByRole("heading", { name: "Sign In" })).toBeVisible();
	await page.goto("/todo");
	await expect(page).toHaveURL(/\/login$/);
});

test("the todo page needs a login", async ({ page }) => {
	await page.goto("/todo");

	await expect(page).toHaveURL(/\/login$/);
	await expect(page.getByLabel("Email")).toHaveValue("");
	await expect(page.getByLabel("Password")).toHaveValue("");
});

test("users cannot see or change each other's todos", async ({
	page,
	browser,
	request,
}) => {
	const alice = await registerUser(request, "Alice");
	const bob = await registerUser(request, "Bob");
	await logIn(page, alice);
	await page.getByPlaceholder("What needs to be done?").fill("Alice's secret");
	await page.getByRole("button", { name: "Add Task" }).click();
	await expect(page.getByText("Alice's secret")).toBeVisible();
	const aliceTodos = await page.request.get(`/api/v1/todos/`);
	const aliceTodoId = (
		(await aliceTodos.json()) as { data: { items: Array<{ id: number }> } }
	).data.items[0]?.id;

	const bobContext = await browser.newContext();
	const bobPage = await bobContext.newPage();
	await logIn(bobPage, bob);

	await expect(bobPage.getByText("No tasks yet")).toBeVisible();
	const update = await bobPage.request.patch(`/api/v1/todos/${aliceTodoId}`, {
		data: { title: "changed by Bob" },
	});
	const profile = await bobPage.request.get(`/api/v1/users/me`);
	expect(update.status()).toBe(404);
	expect(
		((await profile.json()) as { data: { email: string } }).data.email
	).toBe(bob.email);
	await bobContext.close();

	await page.reload();
	await expect(page.getByText("Alice's secret")).toBeVisible();
});

test("the login page explains the rate limit", async ({ page }) => {
	// The real limiter is covered by backend tests and against the production stack; this
	// checks only how the page shows a 429 to the user.
	await page.route("**/api/v1/auth/login", (route) =>
		route.fulfill({
			status: 429,
			headers: { "Retry-After": "42", "Content-Type": "application/json" },
			body: JSON.stringify({ success: false, message: "Too many attempts." }),
		})
	);
	await page.goto("/login");
	await page.getByLabel("Email").fill("someone@example.com");
	await page.getByLabel("Password").fill("whatever1");
	await page.getByRole("button", { name: "Sign In" }).click();

	await expect(
		page.getByText("Too many attempts. Try again in 42 seconds.")
	).toBeVisible();
});

test("the built app serves its translation files", async ({ request }) => {
	const response = await request.get("/locales/en/translations.json");

	expect(response.headers()["content-type"]).toContain("application/json");
	expect(await response.json()).toHaveProperty("home");
});
