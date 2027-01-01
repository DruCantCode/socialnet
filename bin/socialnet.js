#!/usr/bin/env node
import { spawn } from "node:child_process";
import { ensurePython } from "../js/runtime.js";

try {
  const child = spawn(ensurePython(), ["-m", "socialnet", ...process.argv.slice(2)], { stdio: "inherit" });
  process.on("SIGINT", () => {}); // biarkan proses Python yang menangani Ctrl+C
  child.on("error", (e) => { console.error(`error: ${e.message}`); process.exitCode = 1; });
  child.on("close", (code) => { process.exitCode = code ?? 1; });
} catch (e) {
  console.error(`error: ${e.message}`);
  process.exitCode = 1;
}
