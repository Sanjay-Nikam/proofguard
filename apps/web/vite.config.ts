import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("/node_modules/@codemirror/lang-javascript/") || id.includes("/node_modules/@lezer/javascript/")) return "editor-language";
          if (id.includes("/node_modules/@codemirror/") || id.includes("/node_modules/@lezer/")) return "editor-core";
        },
      },
    },
  },
  server: { proxy: { "/api": process.env.PROOFGUARD_API_TARGET || "http://127.0.0.1:8000" } },
});
