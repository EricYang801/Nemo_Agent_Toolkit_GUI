#!/usr/bin/env node

import { promises as fs } from "node:fs";
import path from "node:path";

const root = process.cwd();
const modeArgIndex = process.argv.indexOf("--mode");
const mode = modeArgIndex >= 0 ? process.argv[modeArgIndex + 1] ?? "cache" : "cache";

const REMOVABLE_DIR_NAMES = new Set([
  "__pycache__",
  ".pytest_cache",
  ".ruff_cache",
  ".mypy_cache",
  ".next",
]);

const REMOVABLE_FILE_NAMES = new Set([".DS_Store", "tsconfig.tsbuildinfo"]);

const REMOVABLE_FILE_SUFFIXES = [".pyc"];

let removedDirs = 0;
let removedFiles = 0;
let prunedRecents = 0;

function shouldRemoveDir(name) {
  return REMOVABLE_DIR_NAMES.has(name) || name.startsWith(".next.stale.") || name.endsWith(".egg-info");
}

function shouldRemoveFile(name) {
  if (REMOVABLE_FILE_NAMES.has(name)) {
    return true;
  }
  return REMOVABLE_FILE_SUFFIXES.some((suffix) => name.endsWith(suffix));
}

async function walkAndClean(startPath) {
  const stack = [startPath];

  while (stack.length > 0) {
    const current = stack.pop();
    if (!current) continue;

    let entries;
    try {
      entries = await fs.readdir(current, { withFileTypes: true });
    } catch {
      continue;
    }

    for (const entry of entries) {
      const fullPath = path.join(current, entry.name);

      if (entry.isDirectory()) {
        if (shouldRemoveDir(entry.name)) {
          await fs.rm(fullPath, { recursive: true, force: true });
          removedDirs += 1;
          continue;
        }
        stack.push(fullPath);
        continue;
      }

      if (entry.isFile() && shouldRemoveFile(entry.name)) {
        await fs.rm(fullPath, { force: true });
        removedFiles += 1;
      }
    }
  }
}

async function pruneRecentProjects() {
  const recentsPath = path.join(root, "workspace", "recent-projects.json");

  let raw;
  try {
    raw = await fs.readFile(recentsPath, "utf-8");
  } catch {
    return;
  }

  let parsed;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return;
  }

  if (!Array.isArray(parsed)) {
    return;
  }

  const filtered = [];

  for (const item of parsed) {
    if (!item || typeof item !== "object") {
      continue;
    }

    const rootPath = item.root_path;
    if (typeof rootPath !== "string" || rootPath.length === 0) {
      continue;
    }

    const resolved = path.isAbsolute(rootPath) ? rootPath : path.resolve(root, rootPath);

    try {
      await fs.access(resolved);
      filtered.push(item);
    } catch {
      prunedRecents += 1;
    }
  }

  await fs.writeFile(recentsPath, JSON.stringify(filtered.slice(0, 8), null, 2), "utf-8");
}

async function main() {
  await walkAndClean(root);

  if (mode === "workspace" || mode === "full") {
    await pruneRecentProjects();
  }

  console.log(
    JSON.stringify(
      {
        mode,
        removedDirs,
        removedFiles,
        prunedRecents,
      },
      null,
      2,
    ),
  );
}

await main();
