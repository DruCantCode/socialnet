// Paket npm ini membungkus mesin Python. Saat pertama dipakai, dibuat virtualenv
// terpisah di folder cache pengguna, jadi Python sistem tidak tersentuh.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const { version } = JSON.parse(readFileSync(join(root, "package.json"), "utf8"));
const windows = process.platform === "win32";

function cacheDir() {
  if (process.env.SOCIALNET_CACHE) return process.env.SOCIALNET_CACHE;
  const base = windows
    ? process.env.LOCALAPPDATA || join(homedir(), "AppData", "Local")
    : process.env.XDG_CACHE_HOME || join(homedir(), ".cache");
  return join(base, "socialnet");
}

function findPython() {
  const check = "import sys; sys.exit(sys.version_info < (3, 10))";
  const options = windows ? [["py", "-3"], ["python"], ["python3"]] : [["python3"], ["python"]];
  if (process.env.SOCIALNET_PYTHON) options.unshift([process.env.SOCIALNET_PYTHON]);
  const found = options.find(
    ([cmd, ...args]) => spawnSync(cmd, [...args, "-c", check], { stdio: "ignore" }).status === 0
  );
  if (!found) {
    throw new Error("socialnet butuh Python 3.10+. Pasang dari https://www.python.org/downloads/ lalu coba lagi.");
  }
  return found;
}

/** Path ke Python dalam virtualenv socialnet; disiapkan bila belum ada. */
export function ensurePython() {
  const venv = join(cacheDir(), `venv-${version}`);
  const python = windows ? join(venv, "Scripts", "python.exe") : join(venv, "bin", "python");
  const ready = join(venv, ".ready");
  if (existsSync(ready) && existsSync(python)) return python;

  const [cmd, ...pre] = findPython();
  process.stderr.write("socialnet: menyiapkan lingkungan Python (sekali saja)...\n");
  mkdirSync(cacheDir(), { recursive: true });
  rmSync(venv, { recursive: true, force: true }); // sisa instalasi yang terputus
  // stdout milik data; keluaran pip dialihkan ke stderr.
  const stdio = ["ignore", 2, 2];
  for (const [c, args] of [
    [cmd, [...pre, "-m", "venv", venv]],
    [python, ["-m", "pip", "install", "--quiet", "--disable-pip-version-check", root]],
  ]) {
    if (spawnSync(c, args, { stdio }).status !== 0) {
      throw new Error("Gagal menyiapkan lingkungan Python; lihat pesan di atas.");
    }
  }
  writeFileSync(ready, version);
  return python;
}
