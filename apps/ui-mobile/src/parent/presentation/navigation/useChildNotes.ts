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

/** Support needs and written notes for one child. Both load together; each saves on its own. */
export function useChildNotes(application: ParentApplicationModule, profileId: string | null): ChildNotesState {
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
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
      const [needs, page] = await Promise.all([application.family.getSupportNeeds(id), application.family.listContextEntries(id)]);
      if (number !== request.current) return;
      setRevision(needs.revision);
      setSaved({ category: needs.category ?? '', note: needs.note ?? '' });
      setCategoryText(needs.category ?? '');
      setNoteText(needs.note ?? '');
      setEntries(page.context_entries);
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
    setError('');
    setEntries([]);
    setSupportSaved(false);
    setEntryTextValue('');
    if (profileId) void read(profileId);
  }, [profileId, read]);

  const supportDirty = category.trim() !== saved.category.trim() || note.trim() !== saved.note.trim();
  const supportInvalid = category.length > SUPPORT_CATEGORY_MAX_CHARS || note.length > SUPPORT_NOTE_MAX_CHARS;
  const entryInvalid = entryText.length > CONTEXT_TEXT_MAX_CHARS;
  const canAddEntry = Boolean(profileId) && loaded && entryText.trim().length > 0 && !entryInvalid && !entrySaving;

  return {
    loading,
    loaded,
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
      if (!profileId || busy.current || !supportDirty || supportInvalid) return;
      busy.current = true;
      setSupportSaving(true);
      setError('');
      void (async () => {
        try {
          const written = await application.family.saveSupportNeeds(profileId, revision, category, note);
          setRevision(written.revision);
          setSaved({ category: category.trim(), note: note.trim() });
          setSupportSaved(true);
        } catch (cause) {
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
      busy.current = true;
      setEntrySaving(true);
      setError('');
      void (async () => {
        try {
          const created = await application.family.addContextEntry(profileId, entryKind, entryText);
          setEntries((current) => [created, ...current]);
          setEntryTextValue('');
        } catch (cause) {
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
