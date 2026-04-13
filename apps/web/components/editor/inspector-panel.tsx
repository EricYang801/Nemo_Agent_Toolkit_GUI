"use client";

import { useMemo } from "react";
import { z } from "zod";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { FileCode2, Plus, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { llmPresets } from "@/lib/defaults";
import { stringifyValue } from "@/lib/utils";
import { useEditorStore } from "@/store/editor-store";

const jsonString = z.string().refine((value) => {
  try {
    JSON.parse(value);
    return true;
  } catch {
    return false;
  }
}, "Must be valid JSON");

const toolSchema = z.object({
  tool_name: z.string().min(2),
  description: z.string().min(4),
  module_path: z.string().min(1),
  input_schema: jsonString,
  output_schema: jsonString,
});

type ToolSchemaValues = z.infer<typeof toolSchema>;

const configFieldOrder: Record<string, string[]> = {
  workflowRoot: [
    "_type",
    "llm_name",
    "tool_names",
    "temperature",
    "max_tokens",
    "timeout",
    "route",
    "verbose",
  ],
  llm: [
    "_type",
    "model_name",
    "base_url",
    "api_key",
    "api_key_var",
    "temperature",
    "max_tokens",
    "request_timeout",
    "timeout",
    "top_p",
  ],
  tool: ["_type", "description", "module_path", "route", "method", "enabled", "timeout"],
};

function orderedConfigEntries(nodeType: string, config: Record<string, unknown>) {
  const order = configFieldOrder[nodeType] ?? [];
  const priority = new Map(order.map((field, index) => [field, index]));

  return Object.entries(config).sort(([left], [right]) => {
    const leftIndex = priority.get(left) ?? Number.MAX_SAFE_INTEGER;
    const rightIndex = priority.get(right) ?? Number.MAX_SAFE_INTEGER;
    if (leftIndex === rightIndex) {
      return left.localeCompare(right);
    }
    return leftIndex - rightIndex;
  });
}

function JsonFieldEditor({
  value,
  onChange,
}: {
  value: Record<string, unknown>;
  onChange: (nextValue: Record<string, unknown>) => void;
}) {
  return (
    <Textarea
      value={JSON.stringify(value, null, 2)}
      rows={10}
      onChange={(event) => {
        try {
          onChange(JSON.parse(event.target.value) as Record<string, unknown>);
        } catch {
          // Keep invalid JSON as a no-op until the user makes it valid again.
        }
      }}
    />
  );
}

export function InspectorPanel() {
  const activeProject = useEditorStore((state) => state.activeProject);
  const selectedNodeId = useEditorStore((state) => state.selectedNodeId);
  const validationIssues = useEditorStore((state) => state.validationIssues);
  const updateNode = useEditorStore((state) => state.updateNode);
  const removeNode = useEditorStore((state) => state.removeNode);
  const generateTool = useEditorStore((state) => state.generateTool);
  const pushToast = useEditorStore((state) => state.pushToast);

  const selectedNode = useMemo(
    () => activeProject?.document.nodes.find((node) => node.id === selectedNodeId) ?? null,
    [activeProject?.document.nodes, selectedNodeId],
  );

  const nodeIssues = validationIssues.filter(
    (issue) => issue.node_id === selectedNode?.id || issue.path?.includes(selectedNode?.name ?? ""),
  );

  const toolForm = useForm<ToolSchemaValues>({
    resolver: zodResolver(toolSchema),
    defaultValues: {
      tool_name: "search_docs",
      description: "Search internal documentation.",
      module_path: "search_docs",
      input_schema: JSON.stringify(
        {
          type: "object",
          properties: {
            query: { type: "string", description: "Search query" },
          },
          required: ["query"],
        },
        null,
        2,
      ),
      output_schema: JSON.stringify(
        {
          type: "object",
          properties: {
            value: { type: "string", description: "Tool response" },
          },
          required: ["value"],
        },
        null,
        2,
      ),
    },
  });

  if (!activeProject) return null;

  return (
    <aside className="inspector-column panel-scroll rounded-md border border-line bg-surface px-4 py-4">
      <div className="mb-5 flex items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">
            Properties Inspector
          </p>
          <p className="mt-2 text-sm text-muted">
            Edit node fields and low-code settings without leaving the graph.
          </p>
        </div>
        {selectedNode ? <Badge>{selectedNode.type}</Badge> : null}
      </div>

      {selectedNode ? (
        <div className="space-y-4">
          <section className="space-y-3">
            <label className="block text-xs font-medium uppercase tracking-wide text-muted">
              Name
            </label>
            <Input
              value={selectedNode.name}
              onChange={(event) =>
                void updateNode(selectedNode.id, (node) => ({
                  ...node,
                  name: event.target.value,
                }))
              }
            />
            <label className="block text-xs font-medium uppercase tracking-wide text-muted">
              Description
            </label>
            <Textarea
              value={selectedNode.description ?? ""}
              rows={3}
              onChange={(event) =>
                void updateNode(selectedNode.id, (node) => ({
                  ...node,
                  description: event.target.value,
                }))
              }
            />
          </section>

          {selectedNode.type === "prompt" ? (
            <section className="space-y-3">
              <label className="block text-xs font-medium uppercase tracking-wide text-muted">
                System Prompt
              </label>
              <Textarea
                value={String(selectedNode.config.content ?? "")}
                rows={10}
                onChange={(event) =>
                  void updateNode(selectedNode.id, (node) => ({
                    ...node,
                    config: {
                      ...node.config,
                      content: event.target.value,
                    },
                  }))
                }
              />
            </section>
          ) : null}

          {selectedNode.type === "llm" ? (
            <section className="space-y-3 rounded-md border border-accentCool/30 bg-accentCool/10 px-3 py-3">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-muted">
                    LLM Backend Presets
                  </p>
                  <p className="mt-1 text-sm text-muted">
                    Groq uses NAT&apos;s `openai` provider against the OpenAI-compatible endpoint.
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(llmPresets).map(([presetKey, preset]) => (
                  <Button
                    key={presetKey}
                    type="button"
                    variant="secondary"
                    className="h-9"
                    onClick={() =>
                      void updateNode(selectedNode.id, (node) => ({
                        ...node,
                        config: {
                          ...preset.defaults,
                        },
                      }))
                    }
                  >
                    {preset.label}
                  </Button>
                ))}
              </div>
            </section>
          ) : null}

          {selectedNode.type !== "prompt" && selectedNode.type !== "configBlock" ? (
            <section className="space-y-3">
              {orderedConfigEntries(selectedNode.type, selectedNode.config).map(([key, value]) => (
                <div key={key} className="space-y-1.5">
                  <label className="block text-xs font-medium uppercase tracking-wide text-muted">
                    {key}
                  </label>
                  <Input
                    type={key === "api_key" ? "password" : "text"}
                    value={String(value ?? "")}
                    onChange={(event) =>
                      void updateNode(selectedNode.id, (node) => ({
                        ...node,
                        config: {
                          ...node.config,
                          [key]:
                            key === "temperature" ||
                            key === "max_tokens" ||
                            key === "timeout" ||
                            key === "request_timeout" ||
                            key === "top_p" ||
                            key === "max_retries" ||
                            key === "seed"
                              ? Number(event.target.value)
                              : key === "verbose"
                                ? event.target.value === "true"
                                : event.target.value,
                        },
                      }))
                    }
                  />
                </div>
              ))}
            </section>
          ) : null}

          {selectedNode.type === "configBlock" ? (
            <section className="space-y-3">
              <label className="block text-xs font-medium uppercase tracking-wide text-muted">
                Origin Section
              </label>
              <Input
                value={String(selectedNode.metadata.origin_section ?? selectedNode.name)}
                onChange={(event) =>
                  void updateNode(selectedNode.id, (node) => ({
                    ...node,
                    metadata: {
                      ...node.metadata,
                      origin_section: event.target.value,
                    },
                    name: event.target.value,
                  }))
                }
              />
              <label className="block text-xs font-medium uppercase tracking-wide text-muted">
                JSON Payload
              </label>
              <JsonFieldEditor
                value={selectedNode.config}
                onChange={(value) =>
                  void updateNode(selectedNode.id, (node) => ({
                    ...node,
                    config: value,
                  }))
                }
              />
            </section>
          ) : null}

          {selectedNode.type !== "configBlock" ? (
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <label className="block text-xs font-medium uppercase tracking-wide text-muted">
                  Advanced Settings
                </label>
                <Button
                  variant="secondary"
                  type="button"
                  className="h-8 px-3 text-xs"
                  onClick={() =>
                    void updateNode(selectedNode.id, (node) => ({
                      ...node,
                      advanced_settings: {
                        ...node.advanced_settings,
                        [`key_${Object.keys(node.advanced_settings).length + 1}`]: "",
                      },
                    }))
                  }
                >
                  <Plus className="mr-1 h-3.5 w-3.5" />
                  Add
                </Button>
              </div>
              {Object.entries(selectedNode.advanced_settings).length === 0 ? (
                <p className="rounded-md border border-dashed border-line px-3 py-3 text-sm text-muted">
                  No advanced key-value pairs yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {Object.entries(selectedNode.advanced_settings).map(([key, value]) => (
                    <div key={key} className="grid grid-cols-[1fr_1fr_auto] gap-2">
                      <Input
                        value={key}
                        onChange={(event) =>
                          void updateNode(selectedNode.id, (node) => {
                            const nextAdvanced = { ...node.advanced_settings };
                            const currentValue = nextAdvanced[key];
                            delete nextAdvanced[key];
                            nextAdvanced[event.target.value] = currentValue;
                            return {
                              ...node,
                              advanced_settings: nextAdvanced,
                            };
                          })
                        }
                      />
                      <Input
                        value={stringifyValue(value)}
                        onChange={(event) =>
                          void updateNode(selectedNode.id, (node) => ({
                            ...node,
                            advanced_settings: {
                              ...node.advanced_settings,
                              [key]: event.target.value,
                            },
                          }))
                        }
                      />
                      <Button
                        variant="ghost"
                        type="button"
                        className="h-10 w-10 px-0"
                        onClick={() =>
                          void updateNode(selectedNode.id, (node) => {
                            const nextAdvanced = { ...node.advanced_settings };
                            delete nextAdvanced[key];
                            return {
                              ...node,
                              advanced_settings: nextAdvanced,
                            };
                          })
                        }
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          ) : null}

          {nodeIssues.length > 0 ? (
            <section className="space-y-2">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">
                Inline Issues
              </p>
              {nodeIssues.map((issue) => (
                <div
                  key={`${issue.message}-${issue.path}`}
                  className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-warning"
                >
                  <p>{issue.message}</p>
                  {issue.path ? <p className="mt-1 text-xs text-muted">{issue.path}</p> : null}
                </div>
              ))}
            </section>
          ) : null}

          <Button
            variant="danger"
            className="w-full"
            onClick={() => void removeNode(selectedNode.id)}
          >
            Remove Node
          </Button>
        </div>
      ) : (
        <div className="space-y-5">
          <section className="rounded-md border border-dashed border-line px-4 py-4">
            <p className="text-sm font-medium">No node selected</p>
            <p className="mt-2 text-sm leading-6 text-muted">
              Select a node on the canvas to edit model parameters, tool names, prompts, and
              advanced settings.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Badge>LLM</Badge>
              <Badge>Tool</Badge>
              <Badge>Prompt</Badge>
              <Badge>Advanced</Badge>
            </div>
          </section>
          {activeProject.document.raw_blocks.length > 0 ? (
            <section className="rounded-md border border-warning/40 bg-warning/10 px-4 py-4">
              <p className="text-sm font-semibold text-warning">Source-only raw blocks</p>
              <div className="mt-3 space-y-2">
                {activeProject.document.raw_blocks.map((block) => (
                  <div
                    key={block.id}
                    className="rounded-md border border-warning/20 bg-black/10 px-3 py-2"
                  >
                    <p className="text-sm">{block.title}</p>
                    <p className="mt-1 text-xs text-muted">{block.note}</p>
                  </div>
                ))}
              </div>
            </section>
          ) : null}
        </div>
      )}

      <section className="mt-6 border-t border-line pt-5">
        <div className="mb-3 flex items-center gap-2">
          <FileCode2 className="h-4 w-4 text-accentWarm" />
          <p className="text-sm font-semibold">Custom Tool Skeleton</p>
        </div>
        <form
          className="space-y-3"
          onSubmit={toolForm.handleSubmit(async (values) => {
            try {
              await generateTool({
                tool_name: values.tool_name,
                description: values.description,
                module_path: values.module_path,
                input_schema: JSON.parse(values.input_schema) as Record<string, unknown>,
                output_schema: JSON.parse(values.output_schema) as Record<string, unknown>,
              });
            } catch {
              pushToast({
                tone: "error",
                title: "Tool schema parsing failed",
                detail: "Input and output schema fields must contain valid JSON.",
              });
            }
          })}
        >
          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
              Tool Name
            </label>
            <Input {...toolForm.register("tool_name")} />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
              Description
            </label>
            <Textarea rows={3} {...toolForm.register("description")} />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
              Module Path
            </label>
            <Input {...toolForm.register("module_path")} />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
              Input Schema
            </label>
            <Textarea rows={6} {...toolForm.register("input_schema")} />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
              Output Schema
            </label>
            <Textarea rows={6} {...toolForm.register("output_schema")} />
          </div>
          <Button className="w-full" type="submit">
            Generate Python Skeleton
          </Button>
        </form>
      </section>
    </aside>
  );
}
