import { useCallback, useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import {
  CONTEXT_TEXT_MAX_CHARS,
  type ContextEntry,
  type ContextEntryKind,
} from '../../application/parentFamily';
import { safeParentFlowErrorMessage } from './parentFlowV1';

const NOT_ACCEPTED = 'Nội dung chưa được nhận. Hãy ghi điều bé làm được hoặc trải qua, đừng ghi chẩn đoán.';

function failureText(cause: unknown): string {
  const status = typeof cause === 'object' && cause !== null ? (cause as { status?: unknown }).status : undefined;
  if (status === 400) return NOT_ACCEPTED;
  return safeParentFlowErrorMessage(cause);
}

export type ChildNotesState = {
  loading: boolean;
  loaded: boolean;
  entriesLoaded: boolean;
  entriesError: string;
  error: string;
  entries: ContextEntry[];
  entryKind: ContextEntryKind;
  setEntryKind: (kind: ContextEntryKind) => void;
  entryText: string;
  setEntryText: (value: string) => void;
  entrySaving: boolean;
  entryInvalid: boolean;
  canAddEntry: boolean;
  addEntry: () => void;
  reload: () => void;
};

/** The notes a parent writes about one child. A late answer for another child is dropped. */
export function useChildNotes(application: ParentApplicationModule, profileId: string | null): ChildNotesState {
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [entriesLoaded, setEntriesLoaded] = useState(false);
  const [entriesError, setEntriesError] = useState('');
  const [error, setError] = useState('');
  const [entries, setEntries] = useState<ContextEntry[]>([]);
  const [entryKind, setEntryKind] = useState<ContextEntryKind>('OBSERVATION');
  const [entryText, setEntryTextValue] = useState('');
  const [entrySaving, setEntrySaving] = useState(false);
  const request = useRef(0);
  const busy = useRef(false);

  const read = useCallback(async (id: string): Promise<void> => {
    const number = ++request.current;
    setLoading(true);
    try {
      const page = await application.family.listContextEntries(id);
      if (number !== request.current) return;
      setEntries(page.context_entries);
      setEntriesLoaded(true);
      setEntriesError('');
    } catch (cause) {
      if (number !== request.current) return;
      setEntriesLoaded(false);
      setEntriesError(failureText(cause));
    } finally {
      if (number === request.current) {
        setLoaded(true);
        setLoading(false);
      }
    }
  }, [application]);

  useEffect(() => {
    request.current += 1;
    setLoaded(false);
    setEntriesLoaded(false);
    setEntriesError('');
    setError('');
    setEntries([]);
    setEntryTextValue('');
    if (profileId) void read(profileId);
  }, [profileId, read]);

  const entryInvalid = entryText.length > CONTEXT_TEXT_MAX_CHARS;
  const canAddEntry = Boolean(profileId) && entriesLoaded && entryText.trim().length > 0 && !entryInvalid && !entrySaving;

  return {
    loading,
    loaded,
    entriesLoaded,
    entriesError,
    error,
    entries,
    entryKind,
    setEntryKind,
    entryText,
    setEntryText: setEntryTextValue,
    entrySaving,
    entryInvalid,
    canAddEntry,
    addEntry: () => {
      if (!profileId || busy.current || !canAddEntry) return;
      const number = request.current;
      busy.current = true;
      setEntrySaving(true);
      setError('');
      void (async () => {
        try {
          const created = await application.family.addContextEntry(profileId, entryKind, entryText);
          if (number !== request.current) return;
          setEntries((current) => [created, ...current]);
          setEntryTextValue('');
        } catch (cause) {
          if (number !== request.current) return;
          setError(failureText(cause));
        } finally {
          busy.current = false;
          setEntrySaving(false);
        }
      })();
    },
    reload: () => { setError(''); if (profileId) void read(profileId); },
  };
}
