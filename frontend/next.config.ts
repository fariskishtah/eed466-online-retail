import type { NextConfig } from "next";

// Optional: NEXT_PUBLIC_BASE_PATH serves the app under a sub-path; NEXT_PUBLIC_DATA_BASE_URL points the
// browser at a different origin/path for the JSON assets (default: same origin, <basePath>/data).
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

const nextConfig: NextConfig = {
  basePath,
  reactStrictMode: true,
  poweredByHeader: false,
};

export default nextConfig;
