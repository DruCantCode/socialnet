import { spawn } from "node:child_process";
import { ensurePython } from "./runtime.js";

function run(command, positional, options = {}) {
  const args = ["-m", "socialnet", command, "--format", "json"];
  if (options.limit !== undefined) args.push("--limit", String(options.limit));
  if (options.delay !== undefined) args.push("--delay", String(options.delay));
  if (options.cookies) args.push("--cookies", options.cookies);
  if (options.envFile) args.push("--env-file", options.envFile);
  if (options.raw) args.push("--raw");
  args.push("--", ...positional); // input pengguna tidak pernah dibaca sebagai opsi
  return new Promise((resolve, reject) => {
    const child = spawn(ensurePython(), args, {
      env: { ...process.env, ...options.credentials, PYTHONIOENCODING: "utf-8" },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let out = "", err = "";
    child.stdout.setEncoding("utf8").on("data", (d) => (out += d));
    child.stderr.setEncoding("utf8").on("data", (d) => (err += d));
    child.on("error", reject);
    child.on("close", (code) => {
      if (code !== 0) return reject(new Error(err.trim().replace(/^error: /, "") || `exit code ${code}`));
      try { resolve(JSON.parse(out)); } catch (e) { reject(e); }
    });
  });
}

export const get = async (url, options) => (await run("get", [url], options))[0];
export const profile = async (platform, account, options) => (await run("profile", [platform, account], options))[0];
export const posts = (platform, account, options) => run("posts", [platform, account], options);
export const search = (platform, query, options) => run("search", [platform, query], options);
export const comments = (url, options) => run("comments", [url], options);
/** Ekstrak file HTML yang disimpan dari browser. */
export const parse = async (file, { raw } = {}) => (await run("parse", [file], { raw }))[0];
