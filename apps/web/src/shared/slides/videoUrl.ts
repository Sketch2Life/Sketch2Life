/** Client mirror of the backend `parse_video_url`: https YouTube or Vimeo links only, nothing is fetched. */
const YOUTUBE_ID = /^[A-Za-z0-9_-]{11}$/;
const VIMEO_ID = /^[0-9]{1,12}$/;
const MAX_URL_CHARS = 2048;

export function parseVideoUrl(raw: string): { provider: "YOUTUBE" | "VIMEO"; video_id: string } | null {
  if (typeof raw !== "string" || !raw || raw.length > MAX_URL_CHARS || /[^\x21-\x7E]/.test(raw) || raw.includes("#")) return null;
  let url: URL;
  try { url = new URL(raw); } catch { return null; }
  const authority = raw.replace(/^https:\/\//i, "").split(/[/?#]/)[0];
  if (url.protocol !== "https:" || !url.hostname || /[:@]/.test(authority)) return null;
  const host = url.hostname.toLowerCase();
  const path = url.pathname;
  const tail = (prefix: string) => (path.startsWith(prefix) ? path.slice(prefix.length) : "");
  if (host === "youtube.com" || host === "www.youtube.com" || host === "m.youtube.com") {
    if (path === "/watch") {
      const pairs = [...url.searchParams.entries()];
      return pairs.length === 1 && pairs[0][0] === "v" && YOUTUBE_ID.test(pairs[0][1]) ? { provider: "YOUTUBE", video_id: pairs[0][1] } : null;
    }
    const id = tail("/embed/");
    return !url.search && YOUTUBE_ID.test(id) ? { provider: "YOUTUBE", video_id: id } : null;
  }
  if (host === "youtu.be" && !url.search) { const id = tail("/"); return YOUTUBE_ID.test(id) ? { provider: "YOUTUBE", video_id: id } : null; }
  if ((host === "youtube-nocookie.com" || host === "www.youtube-nocookie.com") && !url.search) { const id = tail("/embed/"); return YOUTUBE_ID.test(id) ? { provider: "YOUTUBE", video_id: id } : null; }
  if (host === "vimeo.com" && !url.search) { const id = tail("/"); return VIMEO_ID.test(id) ? { provider: "VIMEO", video_id: id } : null; }
  if (host === "player.vimeo.com" && !url.search) { const id = tail("/video/"); return VIMEO_ID.test(id) ? { provider: "VIMEO", video_id: id } : null; }
  return null;
}
