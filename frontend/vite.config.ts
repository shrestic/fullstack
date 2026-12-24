import react from "@vitejs/plugin-react-swc";
import path from "node:path";
import { normalizePath } from "vite";
import { viteStaticCopy } from "vite-plugin-static-copy";
import { defineConfig } from "vitest/config";
import tailwindcss from "@tailwindcss/vite";

// https://vitejs.dev/config/
export default defineConfig({
	plugins: [
		react(),
		tailwindcss(),
		viteStaticCopy({
			targets: [
				{
					src: normalizePath(path.resolve("./src/assets/locales")),
					dest: normalizePath(path.resolve("./dist")),
				},
			],
		}),
	],
	test: {
		environment: "jsdom",
		setupFiles: ["./vitest.setup.ts"],
		css: true,
		globals: true,
		coverage: {
			provider: "v8",
			include: ["src/**/*.{ts,tsx}"],
			// Floors at today's numbers (UI is covered by E2E); raise them as unit tests land
			thresholds: { lines: 10, functions: 2, branches: 20, statements: 10 },
		},
	},
	server: {
		host: true,
		strictPort: true,
		// Same origin for the browser: the auth cookie works without CORS. Compose sets the
		// target to the backend service, Playwright to its own throwaway backend.
		proxy: {
			"/api": process.env["API_PROXY_TARGET"] ?? "http://localhost:8000",
		},
	},
	preview: {
		strictPort: true,
		proxy: {
			"/api": process.env["API_PROXY_TARGET"] ?? "http://localhost:8000",
		},
	},
});
