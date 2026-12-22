import { useCallback, useEffect, useState } from "react";

/** A list that grows page by page. Starts again when `read` changes, so give it a stable function. */
export function usePages<T>(
  read: (cursor?: string) => Promise<{ items: T[]; next_cursor: string | null }>,
) {
  const [items, setItems] = useState<T[]>();
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (after?: string, current: () => boolean = () => true) => {
      setBusy(true);
      setError(undefined);
      try {
        const page = await read(after);
        if (!current()) return; // the filter changed meanwhile
        setItems((before) => (after && before ? [...before, ...page.items] : page.items));
        setCursor(page.next_cursor);
      } catch (problem) {
        if (!current()) return;
        setError(problem);
      }
      setBusy(false);
    },
    [read],
  );
  useEffect(() => {
    let current = true;
    setItems(undefined);
    setCursor(null);
    load(undefined, () => current);
    return () => {
      current = false;
    };
  }, [load]);
  return { items, error, busy, more: cursor ? () => load(cursor) : undefined, load };
}
