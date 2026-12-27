// Rules for a teacher's linked video in the child app (FEAT-113 amendment 2). No framework here.

const EMBED_HOSTS = ['www.youtube-nocookie.com', 'player.vimeo.com'];
/** The player may load only its own host; every other address (related videos, ads, links) is refused. */
export function isEmbedHost(url: string): boolean {
  return /^https:\/\//.test(url) && EMBED_HOSTS.includes(url.slice(8).split(/[/?#]/)[0]);
}
/** The credit names the real source: Commons for the built-in media, the teacher's own source for uploads. */
export function sourceName(url: string): string {
  const host = (/^https?:\/\/([^/?#]+)/.exec(url)?.[1] ?? '').replace(/^www\./, '');
  return host.endsWith('wikimedia.org') ? 'Wikimedia Commons' : host || 'Nguồn';
}
