import axios, { isAxiosError } from "axios";

// The backend's envelope for every JSON response (app/dtos/custom_response_dto.py).
export interface ApiResponse<T> {
	success: boolean;
	data: T;
	message: string | null;
	errors: Array<string> | null;
	error_code: string | null;
}

// Same origin in every setup: Vite (dev, E2E) and Caddy (production) proxy /api to the backend,
// so the httpOnly auth cookie is sent without any CORS configuration.
const api = axios.create({ baseURL: "/api/v1", timeout: 10_000 });

const HTTP_TOO_MANY_REQUESTS = 429;
const HTTP_SERVER_ERROR = 500;

export function logApiFailure(error: unknown): void {
	if (!isAxiosError(error)) return;
	const status = error.response?.status;
	const details = {
		method: error.config?.method?.toUpperCase(),
		url: error.config?.url,
		status: status ?? "no response",
		requestId: error.response?.headers["x-request-id"] as string | undefined,
	};
	// 4xx are expected outcomes (not logged in, wrong password); 5xx and network failures are bugs.
	if (status !== undefined && status < HTTP_SERVER_ERROR) {
		console.warn("API request failed", details);
	} else {
		console.error("API request failed", details);
	}
}

api.interceptors.response.use(undefined, (error: unknown) => {
	logApiFailure(error);
	return Promise.reject(
		error instanceof Error ? error : new Error(String(error))
	);
});

/** A message that is safe to show to the user for a failed API call. */
export function getErrorMessage(error: unknown): string {
	if (!isAxiosError<ApiResponse<unknown>>(error) || !error.response) {
		return "Could not reach the server. Check your connection and try again.";
	}
	if (error.response.status === HTTP_TOO_MANY_REQUESTS) {
		const seconds = String(error.response.headers["retry-after"] ?? "");
		return seconds
			? `Too many attempts. Try again in ${seconds} seconds.`
			: "Too many attempts. Try again later.";
	}
	if (error.response.status >= HTTP_SERVER_ERROR) {
		return "Something went wrong on our side. Please try again.";
	}
	return error.response.data.message ?? "The request was rejected.";
}

export default api;
