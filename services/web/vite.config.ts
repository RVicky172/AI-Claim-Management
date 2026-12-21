import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { type Plugin, searchForWorkspaceRoot } from "vite";
import { defineConfig } from "vitest/config";

/** `npm run dev` only. In the image, nginx makes /config.json from environment variables. */
const localSettings: Plugin = {
  name: "local-settings",
  configureServer(server) {
    server.middlewares.use("/config.json", (_request, response) => {
      response.setHeader("Content-Type", "application/json");
      response.end(
        JSON.stringify({
          apiUrl: "http://127.0.0.1:8080",
          firebaseApiKey: "local",
          firebaseProjectId: "demo-claims",
          firebaseEmulatorUrl: "http://127.0.0.1:9099",
        }),
      );
    });
  },
};

export default defineConfig({
  plugins: [react(), tailwindcss(), localSettings],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    port: 5173,
    strictPort: true,
    // contract.test.ts reads the API contract, which is outside this folder.
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), "../../shared/contracts"] },
  },
  // "globals" lets Testing Library clean up after each test.
  test: { environment: "jsdom", globals: true, restoreMocks: true, unstubGlobals: true },
});
