import { AxiosError, AxiosHeaders, type AxiosResponse } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getErrorMessage, logApiFailure } from "./api";

function apiError(
	status: number,
	headers: Record<string, string> = {},
	message: string | null = null
): AxiosError {
	const config = {
		method: "post",
		url: "/auth/login",
		headers: new AxiosHeaders(),
	};
	const response = {
		status,
		headers,
		data: { success: false, data: null, message },
		config,
		statusText: "",
	} as AxiosResponse;
	return new AxiosError(
		"Request failed",
		"ERR_BAD_RESPONSE",
		config,
		null,
		response
	);
}

describe("getErrorMessage", () => {
	it("tells the user how long to wait when rate limited", () => {
		expect(getErrorMessage(apiError(429, { "retry-after": "42" }))).toBe(
			"Too many attempts. Try again in 42 seconds."
		);
	});

	it("shows the backend's message for a rejected request", () => {
		expect(
			getErrorMessage(apiError(401, {}, "Invalid email or password"))
		).toBe("Invalid email or password");
	});

	it("never shows server internals for a 5xx", () => {
		expect(getErrorMessage(apiError(500, {}, "Traceback ..."))).toBe(
			"Something went wrong on our side. Please try again."
		);
	});

	it("explains a network failure", () => {
		expect(getErrorMessage(new Error("socket hang up"))).toBe(
			"Could not reach the server. Check your connection and try again."
		);
	});
});

describe("logApiFailure", () => {
	afterEach(() => {
		vi.restoreAllMocks();
	});

	it("logs a server error with its request id", () => {
		const error = vi
			.spyOn(console, "error")
			.mockImplementation(() => undefined);

		logApiFailure(apiError(500, { "x-request-id": "abc123" }));

		expect(error).toHaveBeenCalledWith("API request failed", {
			method: "POST",
			url: "/auth/login",
			status: 500,
			requestId: "abc123",
		});
	});

	it("logs an expected client error as a warning", () => {
		const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);

		logApiFailure(apiError(401, { "x-request-id": "abc123" }));

		expect(warn).toHaveBeenCalledWith(
			"API request failed",
			expect.objectContaining({ status: 401, requestId: "abc123" })
		);
	});
});
