import "server-only";
import fs from "node:fs";
import path from "node:path";

/** Reads an exported JSON file from public/data at build/render time. Returns null when absent so pages can show
 *  an explicit "unavailable" state instead of inventing values. */
export function readData<T>(name: string): T | null {
  try {
    const p = path.join(process.cwd(), "public", "data", name);
    return JSON.parse(fs.readFileSync(p, "utf8")) as T;
  } catch {
    return null;
  }
}
