import type { NextConfig } from "next";

const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";

const config: NextConfig = {
  // The browser only talks to this app, which passes /api on to the backend.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
  devIndicators: false,
  // Don't let the dev server write extra files into the project.
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default config;
