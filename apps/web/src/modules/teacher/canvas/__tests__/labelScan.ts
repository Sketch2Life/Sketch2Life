/** Shared by the label and kid-classroom scans: the text a person can read or hear from a rendered tree. */
export const FORBIDDEN_LABELS = ["Kho slide", "Bài có sẵn", "Hướng dẫn SVG", "Thư viện"];
/** CANVA_EDITOR_PATTERNS "Do NOT copy": no upsell, share/comment chrome or AI imagery in a kid classroom. */
export const KID_FORBIDDEN = /Pro\b|Premium|Nâng cấp|Chia sẻ|Bình luận|AI tạo ảnh|Tìm ảnh stock|Unsplash|Pexels/i;

export function visibleLabels(root: ParentNode): string {
  const text = (root as Node).textContent ?? "";
  const attrs = Array.from(root.querySelectorAll("[aria-label],[title],[placeholder],[alt]"))
    .flatMap((el) => ["aria-label", "title", "placeholder", "alt"].map((name) => el.getAttribute(name)));
  return [text, ...attrs].filter(Boolean).join("\n");
}
