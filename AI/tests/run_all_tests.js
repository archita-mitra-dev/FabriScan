import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const testFiles = [
  { name: "TypeScript Unit & Integration Tests", cmd: "node", args: ["--loader", "ts-node/esm", path.join(__dirname, "engine.test.ts")] },
  { name: "JavaScript Full Pipeline E2E Tests", cmd: "node", args: [path.join(__dirname, "full_pipeline_e2e.test.js")] },
  { name: "JavaScript Engine Verification Tests", cmd: "node", args: [path.join(__dirname, "engine.test.js")] },
  { name: "TypeScript Spec Compliance Tests (Task D)", cmd: "node", args: ["--loader", "ts-node/esm", path.join(__dirname, "spec_compliance.test.ts")] }
];

async function runTest(test) {
  console.log(`\n======================================================`);
  console.log(`RUNNING: ${test.name}`);
  console.log(`======================================================`);

  return new Promise((resolve, reject) => {
    const proc = spawn(test.cmd, test.args, {
      stdio: "inherit",
      shell: true
    });

    proc.on("close", (code) => {
      if (code === 0) {
        console.log(`[SUCCESS] ${test.name}`);
        resolve();
      } else {
        console.error(`[FAILED] ${test.name} exited with code ${code}`);
        reject(new Error(`Test suite failed: ${test.name}`));
      }
    });
  });
}

async function main() {
  console.log("Starting Maruti FabriScan Full Test Suite Execution...\n");
  for (const test of testFiles) {
    try {
      await runTest(test);
    } catch (err) {
      console.error("\nTEST SUITE RUN TERMINATED WITH FAILURE:", err.message);
      process.exit(1);
    }
  }
  console.log("\n======================================================");
  console.log("ALL TEST SUITES PASSED SUCCESSFULLY!");
  console.log("======================================================");
}

main();
