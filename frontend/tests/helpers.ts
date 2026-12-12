import fs from "node:fs";
import path from "node:path";
export const load = <T>(n: string): T => JSON.parse(fs.readFileSync(path.join(__dirname, "..", "public", "data", n), "utf8")) as T;
