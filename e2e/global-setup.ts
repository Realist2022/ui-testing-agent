import { cpSync, rmSync } from "node:fs";

// The tests dismiss findings, which writes to report.json, so they run on a copy.
export default function globalSetup() {
  rmSync("e2e/test-results/reports", { recursive: true, force: true });
  cpSync("e2e/reports", "e2e/test-results/reports", { recursive: true });
}
