"use client";

import Image from "next/image";
import { z } from "zod";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { FileUp, FolderOpen, PlusSquare } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { getExampleImage, useEditorStore } from "@/store/editor-store";

const newProjectSchema = z.object({
  name: z.string().min(2),
  description: z.string().optional(),
});

const importYamlSchema = z.object({
  name: z.string().min(2),
  description: z.string().optional(),
  yaml: z.string().min(10),
});

const openPathSchema = z.object({
  path: z.string().min(2),
});

export function HomeView() {
  const apiAvailable = useEditorStore((state) => state.apiAvailable);
  const recentProjects = useEditorStore((state) => state.recentProjects);
  const exampleProjects = useEditorStore((state) => state.exampleProjects);
  const createProject = useEditorStore((state) => state.createProject);
  const importYamlProject = useEditorStore((state) => state.importYamlProject);
  const openExample = useEditorStore((state) => state.openExample);
  const openProjectById = useEditorStore((state) => state.openProjectById);
  const openProjectByPath = useEditorStore((state) => state.openProjectByPath);

  const newProjectForm = useForm<z.infer<typeof newProjectSchema>>({
    resolver: zodResolver(newProjectSchema),
    defaultValues: {
      name: "My NAT Workflow",
      description: "Local-first workflow authoring project",
    },
  });

  const importYamlForm = useForm<z.infer<typeof importYamlSchema>>({
    resolver: zodResolver(importYamlSchema),
    defaultValues: {
      name: "Imported Workflow",
      description: "Imported from YAML",
      yaml: "workflow:\n  _type: react_agent\n  verbose: true\nllms: {}\nfunctions: {}\n",
    },
  });

  const openPathForm = useForm<z.infer<typeof openPathSchema>>({
    resolver: zodResolver(openPathSchema),
    defaultValues: {
      path: "",
    },
  });

  return (
    <main className="min-h-screen bg-[#121514] px-4 py-6 md:px-6">
      <div className="mx-auto max-w-[1600px]">
        <header className="mb-6 flex flex-col gap-3 rounded-md border border-line bg-surface px-5 py-5">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold">NeMo Agent Toolkit Workflow Editor</h1>
            <span className="rounded-md border border-accent/60 bg-accent/10 px-2 py-1 text-xs font-medium text-accent">
              MVP
            </span>
          </div>
          <p className="max-w-3xl text-sm leading-6 text-muted">
            Start a local project, import YAML, or open a packaged example. The editor keeps NAT
            workflow sections, source-only raw blocks, validation, test runs, and custom tool
            generation in one place.
          </p>
          {!apiAvailable ? (
            <div className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
              API backend is offline. The launcher is still visible, but project actions require
              `apps/api` to be running on `NEXT_PUBLIC_API_BASE_URL`.
            </div>
          ) : (
            <div className="rounded-md border border-accent/40 bg-accent/10 px-3 py-2 text-sm text-accent">
              Onboarding: 1) create or import a project, 2) connect llm/tool nodes to the workflow
              root, 3) validate, then test run through `nat` CLI or a running NAT server.
            </div>
          )}
        </header>

        <section className="grid gap-4 xl:grid-cols-[1.1fr_1.1fr_0.9fr]">
          <Card className="px-4 py-4">
            <div className="mb-4 flex items-center gap-2">
              <PlusSquare className="h-4 w-4 text-accent" />
              <h2 className="text-sm font-semibold">New Project</h2>
            </div>
            <form
              className="space-y-3"
              onSubmit={newProjectForm.handleSubmit(async (values) => {
                await createProject(values);
              })}
            >
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                  Project Name
                </label>
                <Input {...newProjectForm.register("name")} />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                  Description
                </label>
                <Textarea rows={4} {...newProjectForm.register("description")} />
              </div>
              <Button className="w-full" type="submit" disabled={!apiAvailable}>
                Create Local Project
              </Button>
            </form>
          </Card>

          <Card className="px-4 py-4">
            <div className="mb-4 flex items-center gap-2">
              <FileUp className="h-4 w-4 text-accentCool" />
              <h2 className="text-sm font-semibold">Import YAML</h2>
            </div>
            <form
              className="space-y-3"
              onSubmit={importYamlForm.handleSubmit(async (values) => {
                await importYamlProject(values);
              })}
            >
              <div className="grid gap-3 md:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                    Project Name
                  </label>
                  <Input {...importYamlForm.register("name")} />
                </div>
                <div>
                  <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                    Description
                  </label>
                  <Input {...importYamlForm.register("description")} />
                </div>
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                  YAML
                </label>
                <Textarea
                  rows={11}
                  className="font-mono text-xs"
                  {...importYamlForm.register("yaml")}
                />
              </div>
              <Button className="w-full" type="submit" disabled={!apiAvailable}>
                Import into Editor
              </Button>
            </form>
          </Card>

          <Card className="px-4 py-4">
            <div className="mb-4 flex items-center gap-2">
              <FolderOpen className="h-4 w-4 text-accentWarm" />
              <h2 className="text-sm font-semibold">Open Existing Project</h2>
            </div>
            <form
              className="space-y-3"
              onSubmit={openPathForm.handleSubmit(async (values) => {
                await openProjectByPath(values.path);
              })}
            >
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-muted">
                  Filesystem Path
                </label>
                <Input placeholder="/absolute/path/to/project" {...openPathForm.register("path")} />
              </div>
              <Button className="w-full" type="submit" disabled={!apiAvailable}>
                Open by Path
              </Button>
            </form>

            <div className="mt-5 border-t border-line pt-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">
                Recent Projects
              </p>
              <div className="mt-3 space-y-2">
                {recentProjects.length === 0 ? (
                  <div className="rounded-md border border-dashed border-line px-3 py-3 text-sm text-muted">
                    No recent projects yet.
                  </div>
                ) : (
                  recentProjects.map((project) => (
                    <button
                      type="button"
                      key={project.id}
                      className="w-full rounded-md border border-line bg-white/[0.03] px-3 py-3 text-left transition-colors hover:border-accent/50 hover:bg-white/[0.05]"
                      onClick={() => void openProjectById(project.id)}
                    >
                      <p className="text-sm font-medium">{project.name}</p>
                      <p className="mt-1 text-xs text-muted">{project.root_path}</p>
                    </button>
                  ))
                )}
              </div>
            </div>
          </Card>
        </section>

        <section className="mt-6">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
              Open Example
            </h2>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            {exampleProjects.map((example) => {
              const imageUrl = getExampleImage(example.id);
              return (
                <Card key={example.id} className="overflow-hidden">
                  <div className="grid min-h-[260px] grid-cols-1 md:grid-cols-[240px_minmax(0,1fr)]">
                    <div className="relative min-h-[180px]">
                      {imageUrl ? (
                        <Image
                          src={imageUrl}
                          alt={example.name}
                          fill
                          className="object-cover"
                          sizes="(max-width: 768px) 100vw, 240px"
                        />
                      ) : null}
                    </div>
                    <div className="flex flex-col justify-between px-4 py-4">
                      <div>
                        <p className="text-lg font-semibold">{example.name}</p>
                        <p className="mt-2 text-sm leading-6 text-muted">{example.description}</p>
                        <p className="mt-4 text-xs uppercase tracking-wide text-muted">
                          {example.root_path}
                        </p>
                      </div>
                      <div className="mt-5">
                        <Button
                          onClick={() => void openExample(example.id)}
                          disabled={!apiAvailable}
                        >
                          Open Example
                        </Button>
                      </div>
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        </section>
      </div>
    </main>
  );
}
