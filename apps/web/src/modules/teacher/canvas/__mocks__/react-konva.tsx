/** Test double for react-konva: every node becomes div[data-konva] with its scalar props as data-* attributes. */
import type { ReactNode } from "react";

function node(kind: string) {
  const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
    const data: Record<string, string> = {};
    for (const [key, value] of Object.entries(props)) {
      if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") data[`data-${key.toLowerCase()}`] = String(value);
    }
    return <div data-konva={kind} {...data}>{children}</div>;
  };
  Node.displayName = `Mock${kind}`;
  return Node;
}

export const Stage = node("Stage");
export const Layer = node("Layer");
export const Group = node("Group");
export const Rect = node("Rect");
export const Ellipse = node("Ellipse");
export const Line = node("Line");
export const Arrow = node("Arrow");
export const Star = node("Star");
export const RegularPolygon = node("RegularPolygon");
export const Text = node("Text");
export const Image = node("Image");
export const Transformer = node("Transformer");
