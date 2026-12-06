import { useCallback, useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import {
  CONTEXT_TEXT_MAX_CHARS,
  SUPPORT_CATEGORY_MAX_CHARS,
  SUPPORT_NOTE_MAX_CHARS,
  type ContextEntry,
  type ContextEntryKind,
} from '../../application/parentFamily';
import { safeParentFlowErrorMessage } from './parentFlowV1';

const NOT_ACCEPTED = 'Nội dung chưa được nhận. Hãy mô tả cách hỗ trợ bé, đừng ghi chẩn đoán.';
const CHANGED_ELSEWHERE = 'Ghi chú đã được sửa ở nơi khác nên mình tải lại bản mới. Bạn xem rồi lưu lại nhé.';

function failureText(cause: unknown): string {
  const status = typeof cause === 'object' && cause !== null ? (cause as { status?: unknown }).status : undefined;
  if (status === 400) return NOT_ACCEPTED;
  if (status === 409) return CHANGED_ELSEWHERE;
  return safeParentFlowErrorMessage(cause);
}

export type ChildNotesState = {
  loading: boolean;
  loaded: boolean;
  supportLoaded: boolean;
  entriesLoaded: boolean;
  supportError: string;
  entriesError: string;
  error: string;
  category: string;
  note: string;
  setCategory: (value: string) => void;
  setNote: (value: string) => void;
  supportDirty: boolean;
  supportSaved: boolean;
  supportSaving: boolean;
  supportInvalid: boolean;
  saveSupport: () => void;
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

/** Support needs and ordinary notes load independently; either remains usable if the other fails. */
export function useChildNotes(application: ParentApplicationModule, profileId: string | null): ChildNotesState {
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [supportLoaded, setSupportLoaded] = useState(false);
  const [entriesLoaded, setEntriesLoaded] = useState(false);
  const [supportError, setSupportError] = useState('');
  const [entriesError, setEntriesError] = useState('');
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const [saved, setSaved] = useState({ category: '', note: '' });
  const [category, setCategoryText] = useState('');
  const [note, setNoteText] = useState('');
  const [supportSaved, setSupportSaved] = useState(false);
  const [supportSaving, setSupportSaving] = useState(false);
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
      const [needs, page] = await Promise.allSettled([application.family.getSupportNeeds(id), application.family.listContextEntries(id)]);
      if (number !== request.current) return;
      setSupportLoaded(needs.status === 'fulfilled');
      setEntriesLoaded(page.status === 'fulfilled');
      setSupportError('');
      setEntriesError('');
      if (needs.status === 'fulfilled') {
        setRevision(needs.value.revision);
        setSaved({ category: needs.value.category ?? '', note: needs.value.note ?? '' });
        setCategoryText(needs.value.category ?? '');
        setNoteText(needs.value.note ?? '');
      } else {
        setSupportError('Thông tin hỗ trợ bé hiện chưa khả dụng.');
      }
      if (page.status === 'fulfilled') setEntries(page.value.context_entries);
      else setEntriesError(failureText(page.reason));
      setLoaded(true);
    } catch (cause) {
      if (number === request.current) setError(failureText(cause));
    } finally {
      if (number === request.current) setLoading(false);
    }
  }, [application]);

  useEffect(() => {
    request.current += 1;
    setLoaded(false);
    setSupportLoaded(false);
    setEntriesLoaded(false);
    setSupportError('');
    setEntriesError('');
    setRevision(0);
    setSaved({ category: '', note: '' });
    setCategoryText('');
    setNoteText('');
    setError('');
    setEntries([]);
    setSupportSaved(false);
    setEntryTextValue('');
    if (profileId) void read(profileId);
  }, [profileId, read]);

  const supportDirty = category.trim() !== saved.category.trim() || note.trim() !== saved.note.trim();
  const supportInvalid = category.length > SUPPORT_CATEGORY_MAX_CHARS || note.length > SUPPORT_NOTE_MAX_CHARS;
  const entryInvalid = entryText.length > CONTEXT_TEXT_MAX_CHARS;
  const canAddEntry = Boolean(profileId) && entriesLoaded && entryText.trim().length > 0 && !entryInvalid && !entrySaving;

  return {
    loading,
    loaded,
    supportLoaded,
    entriesLoaded,
    supportError,
    entriesError,
    error,
    category,
    note,
    setCategory: (value) => { setSupportSaved(false); setCategoryText(value); },
    setNote: (value) => { setSupportSaved(false); setNoteText(value); },
    supportDirty,
    supportSaved,
    supportSaving,
    supportInvalid,
    saveSupport: () => {
      if (!profileId || !supportLoaded || busy.current || !supportDirty || supportInvalid) return;
      const number = request.current;
      busy.current = true;
      setSupportSaving(true);
      setError('');
      void (async () => {
        try {
          const written = await application.family.saveSupportNeeds(profileId, revision, category, note);
          if (number !== request.current) return;
          setRevision(written.revision);
          setSaved({ category: category.trim(), note: note.trim() });
          setSupportSaved(true);
        } catch (cause) {
          if (number !== request.current) return;
          setError(failureText(cause));
          if ((cause as { status?: unknown })?.status === 409) await read(profileId);
        } finally {
          busy.current = false;
          setSupportSaving(false);
        }
      })();
    },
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
