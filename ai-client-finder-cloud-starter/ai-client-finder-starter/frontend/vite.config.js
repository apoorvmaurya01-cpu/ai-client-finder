import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // For GitHub Pages project sites, change to `/<repository-name>/`.
  // For Cloudflare Pages, keep `/`.
  base: process.env.VITE_BASE_PATH || "/",
});
