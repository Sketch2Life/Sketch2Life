/** Test double for react-konva: every node becomes div[data-konva] with its scalar props as data-* attributes. */
import { useImperativeHandle, useLayoutEffect, type ReactNode, type Ref } from "react";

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

/** Live and peak Stage counts and Stage renders, so tests can count how many stages are mounted at once. */
export const stageStats = {
  live: 0,
  max: 0,
  renders: 0,
  reset() { this.live = 0; this.max = 0; this.renders = 0; },
};

const StageNode = node("Stage");
/** A Stage whose ref offers the few stage methods the app calls (toBlob for snapshots, batchDraw, find). */
export const Stage = ({ ref, ...props }: Record<string, unknown> & { ref?: Ref<unknown>; children?: ReactNode }) => {
  stageStats.renders += 1;
  useLayoutEffect(() => {
    stageStats.live += 1;
    stageStats.max = Math.max(stageStats.max, stageStats.live);
    return () => { stageStats.live -= 1; };
  }, []);
  useImperativeHandle(ref, () => ({
    toBlob: async () => new Blob(["jpeg"], { type: "image/jpeg" }),
    batchDraw: () => {},
    find: () => [],
  }), []);
  return <StageNode {...props} />;
};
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
export const Shape = node("Shape");
