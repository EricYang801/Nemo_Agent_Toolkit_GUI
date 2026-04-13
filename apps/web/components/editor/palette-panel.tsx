"use client";

import { useMemo } from "react";
import { Boxes, Bot, FileCog, Wrench } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { useEditorStore } from "@/store/editor-store";

const categoryIcon = {
  Workflow: Boxes,
  Models: Bot,
  Tools: Wrench,
  "Advanced / Custom": FileCog,
} as const;

export function PalettePanel() {
  const catalog = useEditorStore((state) => state.catalog);
  const addNodeFromComponent = useEditorStore((state) => state.addNodeFromComponent);

  const grouped = useMemo(
    () =>
      catalog.reduce<Record<string, typeof catalog>>((accumulator, component) => {
        accumulator[component.category] = [...(accumulator[component.category] ?? []), component];
        return accumulator;
      }, {}),
    [catalog],
  );

  return (
    <aside className="panel-scroll rounded-md border border-line bg-surface px-4 py-4">
      <div className="mb-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">
          Component Library
        </p>
        <p className="mt-2 text-sm text-muted">
          Drag onto the canvas or click to insert at a sensible default position.
        </p>
      </div>
      <div className="space-y-5">
        {Object.entries(grouped).map(([category, components]) => {
          const Icon = categoryIcon[category as keyof typeof categoryIcon] ?? Boxes;
          return (
            <section key={category}>
              <div className="mb-2 flex items-center gap-2">
                <Icon className="h-4 w-4 text-accentCool" />
                <h2 className="text-sm font-semibold">{category}</h2>
                <Badge>{components.length}</Badge>
              </div>
              <div className="space-y-2">
                {components.map((component) => (
                  <Card
                    key={component.id}
                    className="cursor-grab px-3 py-3 transition-colors hover:border-accent/50 hover:bg-white/[0.05]"
                    draggable
                    onDragStart={(event) => {
                      event.dataTransfer.setData("application/x-nat-component", component.id);
                      event.dataTransfer.effectAllowed = "move";
                    }}
                    onDoubleClick={() => void addNodeFromComponent(component.id)}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="text-sm font-medium">{component.label}</p>
                        <p className="mt-1 text-xs leading-5 text-muted">{component.description}</p>
                      </div>
                      <Badge>{component.node_type}</Badge>
                    </div>
                  </Card>
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </aside>
  );
}
