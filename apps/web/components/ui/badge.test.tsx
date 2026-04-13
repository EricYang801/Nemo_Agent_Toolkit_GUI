import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Badge } from "@/components/ui/badge";

describe("Badge", () => {
  it("renders label and warning tone classes", () => {
    render(<Badge tone="warning">warning</Badge>);

    const element = screen.getByText("warning");
    expect(element).toBeInTheDocument();
    expect(element.className).toContain("border-warning/60");
    expect(element.className).toContain("text-warning");
  });
});
