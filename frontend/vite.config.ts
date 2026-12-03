import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Local development and preview proxy. The API listens on 8243 natively. The UI's nginx adds the key in Compose;
// here the dev server adds it from P43_API_KEY, which is read from the environment and never written to a file.
const target = process.env.P43_API_URL || "http://127.0.0.1:8243";
const apiKey = process.env.P43_API_KEY || "";
const paths = ["/api", "/health", "/openapi.json", "/docs", "/metrics"];
const proxy = Object.fromEntries(
  paths.map((path) => [
    path,
    {
      target,
      changeOrigin: true,
      configure: (server: { on: (event: string, handler: (req: { setHeader: (k: string, v: string) => void }) => void) => void }) => {
        server.on("proxyReq", (proxyRequest) => {
          if (apiKey) proxyRequest.setHeader("X-API-Key", apiKey);
        });
      },
    },
  ]),
);

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
});
