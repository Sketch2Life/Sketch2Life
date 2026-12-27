import { describe, expect, it } from 'vitest';
import { isEmbedHost, sourceName } from '../guideEmbed';

describe('linked video player', () => {
  it('loads only the privacy-enhanced YouTube and Vimeo player hosts over https', () => {
    expect(isEmbedHost('https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?start=1&end=9')).toBe(true);
    expect(isEmbedHost('https://player.vimeo.com/video/123456789?dnt=1')).toBe(true);
    for (const bad of [
      'http://www.youtube-nocookie.com/embed/x',
      'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
      'https://www.youtube-nocookie.com.evil.example/embed/x',
      'https://evil.example/?https://www.youtube-nocookie.com/',
      'javascript:alert(1)',
    ]) expect(isEmbedHost(bad)).toBe(false);
  });
  it('credits the real source of a photo', () => {
    expect(sourceName('https://commons.wikimedia.org/wiki/File:A.jpg')).toBe('Wikimedia Commons');
    expect(sourceName('https://www.example.org/photo')).toBe('example.org');
    expect(sourceName('')).toBe('Nguồn');
  });
});
