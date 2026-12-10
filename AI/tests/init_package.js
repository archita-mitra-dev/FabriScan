/**
 * QUARANTINED SCRIPT: Stub generation moved to tools/dev_stub/init_stub_package.js
 * Direct overwriting of models/FS-SEG-1.0.0 is prohibited.
 */
import path from "path";
import { fileURLToPath } from "url";
import { spawn } from "child_process";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const stubScript = path.resolve(__dirname, "../tools/dev_stub/init_stub_package.js");

console.warn("⚠️  [NOTICE] init_package.js has been quarantined to tools/dev_stub/init_stub_package.js.");
console.warn("    It only outputs to models/_stub/ and will never overwrite models/FS-SEG-1.0.0.");

spawn("node", [stubScript], { stdio: "inherit", shell: true });

