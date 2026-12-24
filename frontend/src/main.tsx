import { QueryClient } from "@tanstack/react-query";
import { createRouter } from "@tanstack/react-router";
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.tsx";
import { routeTree } from "./routeTree.gen.ts";
import "./styles/tailwind.css";
import "./utils/i18n.ts";
import { Center, ChakraProvider, Spinner } from "@chakra-ui/react";

const queryClient = new QueryClient();
const router = createRouter({ routeTree, context: { queryClient } });

// Failed API calls are logged, with their request id, by the axios interceptor in utils/api.ts.
window.addEventListener("error", (event) => {
	console.error("Uncaught error", event.message);
});
window.addEventListener("unhandledrejection", (event) => {
	console.error("Unhandled promise rejection", String(event.reason));
});

export type TanstackRouter = typeof router;

declare module "@tanstack/react-router" {
	interface Register {
		// This infers the type of our router and registers it across your entire project
		router: TanstackRouter;
	}
}

const rootElement = document.querySelector("#root") as Element;

if (!rootElement.innerHTML) {
	const root = ReactDOM.createRoot(rootElement);
	root.render(
		<ChakraProvider>
			<React.StrictMode>
				<React.Suspense
					fallback={
						<Center minH="100vh">
							<Spinner color="teal.500" size="xl" thickness="4px" />
						</Center>
					}
				>
					<App queryClient={queryClient} router={router} />
				</React.Suspense>
			</React.StrictMode>
		</ChakraProvider>
	);
}
