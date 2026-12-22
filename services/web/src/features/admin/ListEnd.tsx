import { Button } from "../../components/ui/button";
import { ErrorBox, Loading } from "../../parts";
import type { usePages } from "./use-pages";

/** Below every list: the problem, the next page, or that it is loading. */
export function ListEnd<T>({ pages }: { pages: ReturnType<typeof usePages<T>> }) {
  const { error, more, busy, load } = pages;
  return (
    <>
      {error !== undefined && (
        <ErrorBox error={error}>
          <Button onClick={() => (more ? more() : load())}>Try again</Button>
        </ErrorBox>
      )}
      {more && error === undefined && (
        <div className="mt-4 flex justify-center">
          <Button variant="outline" disabled={busy} onClick={more}>
            Show more
          </Button>
        </div>
      )}
      {busy && <Loading />}
    </>
  );
}
