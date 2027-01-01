import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { parse, posts } from "./index.js";

const dir = mkdtempSync(join(tmpdir(), "socialnet-"));
const file = join(dir, "a.html");
writeFileSync(file, '<meta property="og:title" content="Halo 😀"><meta property="og:url" content="https://x.com/a">');

test("parse mengembalikan objek", async () => {
  const item = await parse(file);
  assert.equal(item.title, "Halo 😀");
  assert.equal(item.platform, "twitter");
});

test("cookie diteruskan dan divalidasi", async () => {
  await assert.rejects(posts("instagram", "a", { cookies: { instagram: "rusak" } }), /Cookie instagram tidak terbaca/);
});

test("error Python menjadi Error JS", async () => {
  await assert.rejects(posts("tidakada", "a"), /tidakada/);
});

test("bin meneruskan keluaran dan kode keluar", () => {
  const bin = fileURLToPath(new URL("../bin/socialnet.js", import.meta.url));
  assert.match(spawnSync(process.execPath, [bin, "--version"], { encoding: "utf8" }).stdout, /^socialnet \d/);
  assert.equal(spawnSync(process.execPath, [bin, "parse", "tidak-ada.html"]).status, 1);
});
