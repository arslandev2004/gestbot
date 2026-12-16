/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // This computer only. 5173 is the origin the backend can be told to allow.
  server: { host: "127.0.0.1", port: 5173, strictPort: true },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true },
  test: { environment: "jsdom", setupFiles: "./tests/setup.ts", css: false,
    testTimeout: 30_000 },  // role queries on large screens are slow in jsdom
});
