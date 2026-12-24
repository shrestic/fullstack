import { createFileRoute, redirect } from "@tanstack/react-router";
import { currentUserQuery } from "../hooks/useAuth";
import TodoPage from "../pages/TodoPage";

export const Route = createFileRoute("/todo")({
	beforeLoad: async ({ context }) => {
		try {
			await context.queryClient.ensureQueryData(currentUserQuery);
		} catch {
			// Not logged in (401) or the session expired: the login page is the way back.
			// eslint-disable-next-line @typescript-eslint/only-throw-error
			throw redirect({ to: "/login" });
		}
	},
	component: TodoPage,
});
