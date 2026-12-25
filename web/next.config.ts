import type { NextConfig } from "next";

const config: NextConfig = {
  devIndicators: false,
  // Don't let the dev server write extra files into the project.
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default config;
