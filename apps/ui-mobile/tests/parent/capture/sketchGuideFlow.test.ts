import { describe, expect, it } from 'vitest';
import { ParentApplicationError } from '../../../src/parent/application/ParentApplicationError';
import {
  sketchGuideFailureMessage,
  sketchGuideRequestSubject,
} from '../../../src/parent/presentation/navigation/sketchGuideFlow';

describe('sketch guide flow', () => {
  it.each(['con thỏ', 'con vịt', 'xe buýt', 'xe tải', 'phi hành gia', 'bác nông dân'])(
    'uses the current idea %s after the adult changes the subject',
    (idea: string) => {
      expect(sketchGuideRequestSubject(`  ${idea} `, 'con mèo')).toBe(idea);
    },
  );

  it('uses the selected subject when the idea is blank and falls back to the topic when both are blank', () => {
    expect(sketchGuideRequestSubject('   ', '  con mèo ')).toBe('con mèo');
    expect(sketchGuideRequestSubject('   ', '   ')).toBeUndefined();
  });

  it('tells the adult when no reviewed sample exists for the subject', () => {
    const notFound = new ParentApplicationError('RESOURCE_NOT_FOUND', 'x', undefined, 404);
    expect(sketchGuideFailureMessage(notFound)).toContain('Chưa có mẫu nét vẽ');
  });

  it('keeps a retryable message for any other failure', () => {
    const down = new ParentApplicationError('PROVIDER_UNAVAILABLE', 'x', undefined, 503);
    expect(sketchGuideFailureMessage(down)).toContain('thử lại');
    expect(sketchGuideFailureMessage(new Error('network'))).toContain('thử lại');
  });
});
