import type { ComponentDefinition, ExampleCardMeta, ProjectSummary } from "@/lib/types";

export const fallbackCatalog: ComponentDefinition[] = [
  {
    id: "workflow-root",
    label: "Simple Workflow",
    category: "Workflow",
    description: "A workflow root with common NAT workflow fields.",
    node_type: "workflowRoot",
    defaults: {
      _type: "react_agent",
      verbose: true,
      tool_names: [],
    },
  },
  {
    id: "simple-llm-config",
    label: "Simple LLM",
    category: "Models",
    description: "Model definition for the llms section.",
    node_type: "llm",
    defaults: {
      _type: "nim",
      model_name: "meta/llama-3.1-70b-instruct",
      temperature: 0.2,
      max_tokens: 512,
      timeout: 60,
    },
  },
  {
    id: "groq-llm-config",
    label: "Groq LLM",
    category: "Models",
    description: "Groq via NAT's OpenAI-compatible provider.",
    node_type: "llm",
    defaults: {
      _type: "openai",
      model_name: "llama-3.3-70b-versatile",
      base_url: "https://api.groq.com/openai/v1",
      api_key: "${GROQ_API_KEY}",
      temperature: 0.2,
      max_tokens: 1024,
      request_timeout: 60,
    },
  },
  {
    id: "simple-tool-config",
    label: "Simple Tool",
    category: "Tools",
    description: "Function definition for the functions section.",
    node_type: "tool",
    defaults: {
      _type: "custom_tool",
      description: "Tool description",
    },
  },
  {
    id: "system-prompt",
    label: "System Prompt",
    category: "Workflow",
    description: "Workflow prompt content.",
    node_type: "prompt",
    defaults: {
      content: "You are a concise assistant.",
    },
  },
  {
    id: "optional-config",
    label: "Advanced Config",
    category: "Advanced / Custom",
    description: "Optional config block for general, eval, and future sections.",
    node_type: "configBlock",
    defaults: {
      origin_section: "general",
    },
  },
];

export const fallbackExamples: ProjectSummary[] = [
  {
    id: "simple-llm-tool",
    name: "Groq LLM + Tool",
    description: "Minimal NAT workflow wired to Groq's OpenAI-compatible endpoint.",
    root_path: "examples/simple-llm-tool",
    updated_at: "2026-04-13T00:00:00+00:00",
    is_example: true,
  },
  {
    id: "direct-chat-system-prompt",
    name: "Direct Chat + System Prompt",
    description: "Direct LLM conversation with a workflow-level system prompt.",
    root_path: "examples/direct-chat-system-prompt",
    updated_at: "2026-04-14T00:00:00+00:00",
    is_example: true,
  },
  {
    id: "advanced-raw-block",
    name: "Advanced Raw Block",
    description: "Workflow with a preserved source-only advanced block.",
    root_path: "examples/advanced-raw-block",
    updated_at: "2026-04-13T00:00:00+00:00",
    is_example: true,
  },
];

export const exampleCardMeta: Record<string, ExampleCardMeta> = {
  "simple-llm-tool": {
    imageUrl:
      "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1200&q=80",
  },
  "direct-chat-system-prompt": {
    imageUrl:
      "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80",
  },
  "advanced-raw-block": {
    imageUrl:
      "https://images.unsplash.com/photo-1558655146-d09347e92766?auto=format&fit=crop&w=1200&q=80",
  },
};

export const llmPresets = {
  nim: {
    label: "NVIDIA NIM",
    description: "Use the built-in NAT NIM provider.",
    defaults: {
      _type: "nim",
      model_name: "meta/llama-3.1-70b-instruct",
      temperature: 0.2,
      max_tokens: 1024,
      timeout: 60,
    },
  },
  groq: {
    label: "Groq",
    description: "Use NAT's openai provider against Groq's OpenAI-compatible endpoint.",
    defaults: {
      _type: "openai",
      model_name: "llama-3.3-70b-versatile",
      base_url: "https://api.groq.com/openai/v1",
      api_key: "${GROQ_API_KEY}",
      temperature: 0.2,
      max_tokens: 1024,
      request_timeout: 60,
    },
  },
} as const;
