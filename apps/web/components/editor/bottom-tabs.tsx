"use client";

import { useEffect } from "react";
import { z } from "zod";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { DEFAULT_NAT_SERVER_URL } from "@/lib/api";
import { formatJson } from "@/lib/utils";
import { useEditorStore } from "@/store/editor-store";

const runSchema = z
  .object({
    mode: z.enum(["cli", "server"]),
    input_message: z.string().optional(),
    base_url: z.string().optional(),
    route: z.string().min(1),
    additional_payload: z.string().refine((value) => {
      try {
        JSON.parse(value);
        return true;
      } catch {
        return false;
      }
    }, "Must be valid JSON"),
  })
  .superRefine((values, context) => {
    let parsedPayload: unknown = {};
    try {
      parsedPayload = JSON.parse(values.additional_payload);
    } catch {
      return;
    }

    const payload =
      parsedPayload && typeof parsedPayload === "object"
        ? (parsedPayload as Record<string, unknown>)
        : {};
    const hasMessages = Array.isArray(payload.messages) && payload.messages.length > 0;
    const hasPayloadInputMessage =
      typeof payload.input_message === "string" && payload.input_message.trim().length > 0;
    const hasFormInput = Boolean(values.input_message?.trim());

    if (values.mode === "server" && !values.base_url?.trim()) {
      context.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["base_url"],
        message: "Server mode requires NAT server base URL",
      });
    }

    if (values.mode === "cli" && !hasFormInput) {
      context.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["input_message"],
        message: "CLI mode requires input message",
      });
    }

    if (values.mode === "server" && !hasFormInput && !hasMessages && !hasPayloadInputMessage) {
      context.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["input_message"],
        message: "Provide input_message or messages payload",
      });
    }
  });

type RunFormValues = z.infer<typeof runSchema>;

const tabs = [
  ["yaml", "YAML"],
  ["validation", "Validation"],
  ["run", "Test Run"],
  ["logs", "Logs"],
] as const;

function isChatRoute(route: string) {
  const normalized = route.trim().toLowerCase().replace(/\/$/, "");
  return (
    normalized === "/v1/chat/completions" ||
    normalized === "/chat/completions" ||
    normalized === "/v1/chat" ||
    normalized === "/chat" ||
    normalized === "/v1/chat/stream" ||
    normalized === "/chat/stream"
  );
}

export function BottomTabs() {
  const activeProject = useEditorStore((state) => state.activeProject);
  const activeTab = useEditorStore((state) => state.activeTab);
  const setActiveTab = useEditorStore((state) => state.setActiveTab);
  const yamlDraft = useEditorStore((state) => state.yamlDraft);
  const setYamlDraft = useEditorStore((state) => state.setYamlDraft);
  const applyYamlDraft = useEditorStore((state) => state.applyYamlDraft);
  const refreshYaml = useEditorStore((state) => state.refreshYaml);
  const validateActive = useEditorStore((state) => state.validateActive);
  const validateYamlDraft = useEditorStore((state) => state.validateYamlDraft);
  const validationIssues = useEditorStore((state) => state.validationIssues);
  const runWorkflow = useEditorStore((state) => state.runWorkflow);
  const checkServerHealth = useEditorStore((state) => state.checkServerHealth);
  const runResult = useEditorStore((state) => state.runResult);
  const running = useEditorStore((state) => state.running);
  const checkingServerHealth = useEditorStore((state) => state.checkingServerHealth);
  const serverHealth = useEditorStore((state) => state.serverHealth);

  const runForm = useForm<RunFormValues>({
    resolver: zodResolver(runSchema),
    defaultValues: {
      mode: "cli",
      input_message: "",
      base_url: DEFAULT_NAT_SERVER_URL,
      route: "/generate",
      additional_payload: "{}",
    },
  });

  useEffect(() => {
    if (!activeProject) return;
    runForm.reset({
      mode: "cli",
      input_message: "",
      base_url: DEFAULT_NAT_SERVER_URL,
      route: "/generate",
      additional_payload: "{}",
    });
  }, [activeProject, runForm]);

  const runMode = runForm.watch("mode");

  if (!activeProject) return null;

  return (
    <section className="mt-3 rounded-md border border-line bg-surface">
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
        {tabs.map(([value, label]) => (
          <Button
            key={value}
            variant={activeTab === value ? "default" : "secondary"}
            className="h-9"
            onClick={() => setActiveTab(value)}
          >
            {label}
          </Button>
        ))}
      </div>
      <div className="panel-scroll max-h-[360px] overflow-auto px-4 py-4">
        {activeTab === "yaml" ? (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => void refreshYaml(true)}>Refresh from Canvas</Button>
              <Button variant="secondary" onClick={() => void applyYamlDraft()}>
                Apply YAML to Canvas
              </Button>
              <Button variant="secondary" onClick={() => void validateYamlDraft()}>
                Validate YAML Draft
              </Button>
              {activeProject.document.source.raw_blocks.map((block) => (
                <Badge key={block.id} tone="warning">
                  {block.top_level_key}
                </Badge>
              ))}
            </div>
            <Textarea
              rows={16}
              className="font-mono text-xs"
              value={yamlDraft}
              onChange={(event) => setYamlDraft(event.target.value)}
            />
          </div>
        ) : null}

        {activeTab === "validation" ? (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Button onClick={() => void validateActive()}>Validate Config</Button>
              <Badge
                tone={
                  validationIssues.some((issue) => issue.severity === "error")
                    ? "danger"
                    : validationIssues.length > 0
                      ? "warning"
                      : "success"
                }
              >
                {validationIssues.length} issues
              </Badge>
            </div>
            {validationIssues.length === 0 ? (
              <div className="rounded-md border border-accent/40 bg-accent/10 px-4 py-4 text-sm text-accent">
                No validation issues.
              </div>
            ) : (
              <div className="space-y-3">
                {validationIssues.map((issue, index) => (
                  <div
                    key={`${issue.message}-${index}`}
                    className="rounded-md border border-line bg-white/[0.03] px-4 py-3"
                  >
                    <div className="flex items-center gap-2">
                      <Badge
                        tone={
                          issue.severity === "error"
                            ? "danger"
                            : issue.severity === "warning"
                              ? "warning"
                              : "default"
                        }
                      >
                        {issue.severity}
                      </Badge>
                      <Badge>{issue.category}</Badge>
                    </div>
                    <p className="mt-3 text-sm">{issue.message}</p>
                    <p className="mt-2 text-xs text-muted">
                      {issue.path ?? "document"}
                      {issue.line ? ` · line ${issue.line}` : ""}
                      {issue.column ? `, col ${issue.column}` : ""}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : null}

        {activeTab === "run" ? (
          <form
            className="space-y-4"
            onSubmit={runForm.handleSubmit(async (values) => {
              const additionalPayload = JSON.parse(values.additional_payload) as Record<
                string,
                unknown
              >;

              if (
                values.mode === "server" &&
                isChatRoute(values.route) &&
                values.input_message?.trim() &&
                Array.isArray(additionalPayload.messages) &&
                additionalPayload.messages.length > 0
              ) {
                const messages = additionalPayload.messages
                  .filter(
                    (item): item is Record<string, unknown> =>
                      typeof item === "object" && item !== null,
                  )
                  .map((item) => ({ ...item }));

                let replaced = false;
                for (let index = messages.length - 1; index >= 0; index -= 1) {
                  if (messages[index].role === "user") {
                    messages[index].content = values.input_message.trim();
                    replaced = true;
                    break;
                  }
                }
                if (!replaced) {
                  messages.push({ role: "user", content: values.input_message.trim() });
                }
                additionalPayload.messages = messages;
              }

              await runWorkflow({
                mode: values.mode,
                input_message: values.input_message ?? "",
                base_url: values.base_url,
                route: values.route,
                additional_payload: additionalPayload,
              });
            })}
          >
            <div className="grid gap-4 md:grid-cols-3">
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                  Mode
                </label>
                <select
                  className="h-10 w-full rounded-md border border-line bg-white/[0.04] px-3 text-sm"
                  {...runForm.register("mode")}
                >
                  <option value="server">Server mode</option>
                  <option value="cli">CLI mode</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                  NAT Server Base URL
                </label>
                <Input
                  {...runForm.register("base_url")}
                  disabled={runMode === "cli"}
                  placeholder="http://localhost:8100"
                />
              </div>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                Route
              </label>
              <Input {...runForm.register("route")} disabled={runMode === "cli"} />
            </div>
            <div className="rounded-md border border-line bg-white/[0.03] px-3 py-3 text-sm text-muted">
              Official NAT routes include `/generate` and OpenAI-compatible `/v1/chat/completions`.
            </div>
            {runMode === "server" ? (
              <div className="rounded-md border border-line bg-white/[0.03] px-3 py-3 text-sm text-muted">
                Server mode only works after `nat serve --config_file ... --port 8100` is already
                running. For local test runs without a NAT server, use CLI mode.
              </div>
            ) : (
              <div className="rounded-md border border-line bg-white/[0.03] px-3 py-3 text-sm text-muted">
                CLI mode sends this prompt to the backend and runs `nat run --input ...` from the uv
                environment.
              </div>
            )}
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                Input
              </label>
              <Textarea
                rows={4}
                placeholder={
                  runMode === "server"
                    ? "Optional when Additional Payload already includes messages/input_message"
                    : "CLI prompt"
                }
                {...runForm.register("input_message")}
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                Additional Payload
              </label>
              <Textarea
                rows={6}
                className="font-mono text-xs"
                {...runForm.register("additional_payload")}
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={running}>
                {running ? "Running..." : "Test Run"}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  runForm.setValue("mode", "server", { shouldValidate: true });
                  runForm.setValue("route", "/v1/chat/completions", { shouldValidate: true });
                  runForm.setValue(
                    "additional_payload",
                    JSON.stringify(
                      {
                        model: "nvidia/llama-3.1-8b-instruct",
                        messages: [
                          {
                            role: "system",
                            content: "You are a concise assistant. Reply in 2 sentences.",
                          },
                          {
                            role: "user",
                            content: "Summarize NAT server endpoint options.",
                          },
                        ],
                        stream: false,
                        temperature: 0.2,
                        max_tokens: 200,
                      },
                      null,
                      2,
                    ),
                    { shouldValidate: true },
                  );
                  runForm.setValue("input_message", "", { shouldValidate: true });
                }}
              >
                Load Chat-Completions Example
              </Button>
              <Button
                type="button"
                variant="secondary"
                disabled={runMode !== "server" || checkingServerHealth}
                onClick={() => {
                  const values = runForm.getValues();
                  void checkServerHealth({
                    base_url: values.base_url ?? "",
                    route: values.route,
                  });
                }}
              >
                {checkingServerHealth ? "Checking..." : "Check NAT Server"}
              </Button>
            </div>

            {serverHealth ? (
              <div className="space-y-2 rounded-md border border-line bg-black/10 px-3 py-3 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={serverHealth.healthy ? "success" : "danger"}>
                    {serverHealth.healthy ? "healthy" : "unhealthy"}
                  </Badge>
                  <Badge>{serverHealth.status_code ?? "n/a"}</Badge>
                  <Badge>{serverHealth.checked_url ?? serverHealth.base_url}</Badge>
                </div>
                <p>{serverHealth.detail}</p>
                {serverHealth.hints.length > 0 ? (
                  <ul className="list-disc space-y-1 pl-5 text-xs text-muted">
                    {serverHealth.hints.map((hint) => (
                      <li key={hint}>{hint}</li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : null}

            {runResult ? (
              <div className="space-y-3 rounded-md border border-line bg-white/[0.03] px-4 py-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={runResult.status === "completed" ? "success" : "danger"}>
                    {runResult.status}
                  </Badge>
                  <Badge>{runResult.transport}</Badge>
                  <Badge>{runResult.duration_ms} ms</Badge>
                </div>
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-muted">Output</p>
                  <p className="mt-2 whitespace-pre-wrap text-sm">
                    {runResult.output_text ?? "No text output"}
                  </p>
                </div>
                {runResult.warnings.some((warning) => !warning.includes("Traceback")) ? (
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-muted">
                      Warnings
                    </p>
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
                      {runResult.warnings
                        .filter((warning) => !warning.includes("Traceback"))
                        .slice(0, 4)
                        .map((warning) => (
                          <li key={warning}>{warning}</li>
                        ))}
                    </ul>
                  </div>
                ) : null}
                <div className="grid gap-4 lg:grid-cols-2">
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-muted">
                      Request Payload
                    </p>
                    <pre className="mt-2 overflow-auto rounded-md border border-line bg-black/10 p-3 text-xs">
                      {formatJson(runResult.request_payload)}
                    </pre>
                  </div>
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-muted">
                      Response Payload
                    </p>
                    <pre className="mt-2 overflow-auto rounded-md border border-line bg-black/10 p-3 text-xs">
                      {formatJson(runResult.response_payload)}
                    </pre>
                  </div>
                </div>
              </div>
            ) : null}
          </form>
        ) : null}

        {activeTab === "logs" ? (
          <div className="space-y-4">
            {runResult ? (
              <>
                <div className="grid gap-3 md:grid-cols-4">
                  <div className="rounded-md border border-line bg-white/[0.03] px-3 py-3">
                    <p className="text-xs uppercase tracking-wide text-muted">Started</p>
                    <p className="mt-2 text-sm">{runResult.started_at}</p>
                  </div>
                  <div className="rounded-md border border-line bg-white/[0.03] px-3 py-3">
                    <p className="text-xs uppercase tracking-wide text-muted">Ended</p>
                    <p className="mt-2 text-sm">{runResult.ended_at}</p>
                  </div>
                  <div className="rounded-md border border-line bg-white/[0.03] px-3 py-3">
                    <p className="text-xs uppercase tracking-wide text-muted">Duration</p>
                    <p className="mt-2 text-sm">{runResult.duration_ms} ms</p>
                  </div>
                  <div className="rounded-md border border-line bg-white/[0.03] px-3 py-3">
                    <p className="text-xs uppercase tracking-wide text-muted">Status</p>
                    <p className="mt-2 text-sm">{runResult.status}</p>
                  </div>
                </div>
                <pre className="overflow-auto rounded-md border border-line bg-black/10 p-3 text-xs leading-6">
                  {runResult.logs.join("\n")}
                </pre>
              </>
            ) : (
              <div className="rounded-md border border-dashed border-line px-4 py-4 text-sm text-muted">
                Run a test invocation to populate raw logs and observability metadata.
              </div>
            )}
          </div>
        ) : null}
      </div>
    </section>
  );
}
