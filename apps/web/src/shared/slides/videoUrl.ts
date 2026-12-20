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
  // Path and query come from the raw text, as the server's urlsplit does, so dot-segments and "?" quirks are not normalised away.
  const afterAuthority = raw.slice(raw.indexOf("//") + 2 + authority.length);
  const queryAt = afterAuthority.indexOf("?");
  const path = queryAt < 0 ? afterAuthority : afterAuthority.slice(0, queryAt);
  const query = queryAt < 0 ? "" : afterAuthority.slice(queryAt + 1);
  const tail = (prefix: string) => (path.startsWith(prefix) ? path.slice(prefix.length) : "");
  if (host === "youtube.com" || host === "www.youtube.com" || host === "m.youtube.com") {
    if (path === "/watch") {
      // Server: parse_qsl(strict_parsing=True) refuses empty pairs ("v=ID&") and pairs with no "="; exactly one pair named v.
      const parts = query.split("&");
      if (parts.length !== 1 || !parts[0].includes("=")) return null;
      const eq = parts[0].indexOf("=");
      const decode = (text: string) => { try { return decodeURIComponent(text.replace(/\+/g, " ")); } catch { return null; } };
      const name = decode(parts[0].slice(0, eq));
      const value = decode(parts[0].slice(eq + 1));
      return name === "v" && value !== null && YOUTUBE_ID.test(value) ? { provider: "YOUTUBE", video_id: value } : null;
    }
    const id = tail("/embed/");
    return !query && YOUTUBE_ID.test(id) ? { provider: "YOUTUBE", video_id: id } : null;
  }
  if (host === "youtu.be" && !query) { const id = tail("/"); return YOUTUBE_ID.test(id) ? { provider: "YOUTUBE", video_id: id } : null; }
  if ((host === "youtube-nocookie.com" || host === "www.youtube-nocookie.com") && !query) { const id = tail("/embed/"); return YOUTUBE_ID.test(id) ? { provider: "YOUTUBE", video_id: id } : null; }
  if (host === "vimeo.com" && !query) { const id = tail("/"); return VIMEO_ID.test(id) ? { provider: "VIMEO", video_id: id } : null; }
  if (host === "player.vimeo.com" && !query) { const id = tail("/video/"); return VIMEO_ID.test(id) ? { provider: "VIMEO", video_id: id } : null; }
  return null;
}
