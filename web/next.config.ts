import type { NextConfig } from "next";

const SAFETY_HEADERS = {
  // Other sites can't show GharSet inside their page and trick people into tapping "Call".
  "X-Frame-Options": "DENY",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "same-origin",
  "Permissions-Policy": "camera=(), microphone=(self), geolocation=()",
  "Cross-Origin-Opener-Policy": "same-origin",
};

const config: NextConfig = {
  // The Docker image only needs the files the server really uses.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  poweredByHeader: false,
  productionBrowserSourceMaps: false,
  devIndicators: false,
  // Don't let the dev server write extra files into the project.
  agentRules: false,
  experimental: { agentUpgrade: false },
  headers: async () => [
    {
      source: "/:path*",
      headers: Object.entries(SAFETY_HEADERS).map(([key, value]) => ({ key, value })),
    },
  ],
};

export default config;
