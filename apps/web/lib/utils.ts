import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

import type { GraphNodeType } from "@/lib/types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function nodeAccent(nodeType: GraphNodeType) {
  switch (nodeType) {
    case "workflowRoot":
      return "border-accent bg-accent/10";
    case "llm":
      return "border-accentCool bg-accentCool/10";
    case "tool":
      return "border-accentWarm bg-accentWarm/10";
    case "prompt":
      return "border-warning bg-warning/10";
    case "configBlock":
      return "border-line bg-white/[0.04]";
    default:
      return "border-line bg-white/[0.04]";
  }
}

export function titleForNodeType(nodeType: GraphNodeType) {
  switch (nodeType) {
    case "workflowRoot":
      return "Workflow";
    case "llm":
      return "LLM";
    case "tool":
      return "Tool";
    case "prompt":
      return "Prompt";
    case "configBlock":
      return "Config";
    default:
      return "Node";
  }
}

export function parseInputValue(raw: string): unknown {
  const trimmed = raw.trim();
  if (!trimmed) {
    return "";
  }
  if (trimmed === "true") {
    return true;
  }
  if (trimmed === "false") {
    return false;
  }
  if (!Number.isNaN(Number(trimmed)) && trimmed !== "") {
    return Number(trimmed);
  }
  try {
    return JSON.parse(trimmed);
  } catch {
    return raw;
  }
}

export function stringifyValue(value: unknown) {
  if (typeof value === "string") {
    return value;
  }
  return JSON.stringify(value, null, 2);
}

export function formatJson(value: unknown) {
  return JSON.stringify(value, null, 2);
}

export function makeId(prefix: string) {
  const suffix =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().slice(0, 8)
      : Math.random().toString(36).slice(2, 10);
  return `${prefix}-${suffix}`;
}
