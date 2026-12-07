import { useEffect, useRef, useState } from "react";
import "./SvgDrawing.css";

export interface SvgDrawingDocument {
  view_box: string;
  paths: { path_id: string; d: string; fill: string | null; stroke: string | null; stroke_width: number | null }[];
}

function safeViewBox(value: string) {
  const number = "-?(?:\\d+\\.?\\d*|\\.\\d+)(?:[eE][+-]?\\d+)?";
  return new RegExp(`^\\s*${number}[\\s,]+${number}[\\s,]+${number}[\\s,]+${number}\\s*$`).test(value)
    ? value
    : "0 0 100 100";
}

function safePaint(value: string | null) {
  if (!value) return undefined;
  return /^(?:none|currentColor|#[\da-fA-F]{3,8}|[a-zA-Z]{1,30})$/.test(value) ? value : undefined;
}

/** Renders normalized catalog paths as React elements; no markup from the document is injected. */
export function SvgDrawing({ document, label, thin = false }: { document: SvgDrawingDocument; label: string; thin?: boolean }) {
  return (
    <svg viewBox={safeViewBox(document.view_box)} role="img" aria-label={label}>
      {(Array.isArray(document.paths) ? document.paths : []).map((path, index) => (
        <path
          key={`${path.path_id}-${index}`}
          d={typeof path.d === "string" ? path.d : ""}
          fill={safePaint(path.fill) ?? "none"}
          stroke={safePaint(path.stroke) ?? "currentColor"}
          strokeWidth={thin ? 1.2 : typeof path.stroke_width === "number" && Number.isFinite(path.stroke_width) ? Math.max(0, Math.min(path.stroke_width, 1000)) : 1.5}
          vectorEffect={thin ? "non-scaling-stroke" : undefined}
        />
      ))}
    </svg>
  );
}

/**
 * Small preview of one catalog drawing. The list response carries no drawing, so each mounted row
 * reads its own item, and only once it is near the viewport.
 */
export function SvgThumbnail({ cacheKey, title, load }: {
  cacheKey: string;
  title: string;
  load: () => Promise<{ document?: SvgDrawingDocument | null }>;
}) {
  const frame = useRef<HTMLSpanElement>(null);
  const loader = useRef(load);
  useEffect(() => { loader.current = load; });
  const [visible, setVisible] = useState(() => typeof IntersectionObserver === "undefined");
  const [result, setResult] = useState<{ key: string; document: SvgDrawingDocument | null } | null>(null);

  useEffect(() => {
    if (visible || !frame.current) return undefined;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) setVisible(true);
    }, { rootMargin: "120px" });
    observer.observe(frame.current);
    return () => observer.disconnect();
  }, [visible]);

  useEffect(() => {
    if (!visible) return undefined;
    let active = true;
    Promise.resolve(loader.current())
      .then((value) => { if (active) setResult({ key: cacheKey, document: value?.document ?? null }); })
      .catch(() => { if (active) setResult({ key: cacheKey, document: null }); });
    return () => { active = false; };
  }, [visible, cacheKey]);

  const current = result?.key === cacheKey ? result : null;
  return (
    <span className="s2l-svg-thumb" ref={frame}>
      {current?.document
        ? <SvgDrawing document={current.document} label={`Hình thu nhỏ: ${title}`} thin />
        : <span className="s2l-svg-thumb-empty">{current ? "Không có hình" : "…"}</span>}
    </span>
  );
}
