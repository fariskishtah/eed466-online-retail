import type { NextConfig } from "next";
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

// Optional: NEXT_PUBLIC_BASE_PATH serves the app under a sub-path; NEXT_PUBLIC_DATA_BASE_URL points the
// browser at a different origin/path for the JSON assets (default: same origin, <basePath>/data).
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

// Content hash of the exported JSON, appended to data URLs (?v=) so a new deployment never reads
// JSON cached from an earlier one (the /data/* files are cached for an hour, see vercel.json).
const dataDir = path.join(__dirname, "public", "data");
const h = createHash("sha256");
for (const f of readdirSync(dataDir).filter((n) => n.endsWith(".json")).sort()) h.update(f).update(readFileSync(path.join(dataDir, f)));
const dataVersion = h.digest("hex").slice(0, 12);

const nextConfig: NextConfig = {
  basePath,
  reactStrictMode: true,
  poweredByHeader: false,
  env: { NEXT_PUBLIC_DATA_VERSION: dataVersion },
};

export default nextConfig;
