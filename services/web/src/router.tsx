/** A handful of addresses needs no library. */
import { type AnchorHTMLAttributes, useEffect, useSyncExternalStore } from "react";

const listeners = new Set<() => void>();
let current = window.location.pathname;
let warning: string | undefined;

const mayLeave = () => !warning || window.confirm(warning);
const tell = () => {
  for (const listener of listeners) listener();
};

window.addEventListener("popstate", () => {
  if (mayLeave()) {
    current = window.location.pathname;
    tell();
  } else window.history.pushState(null, "", current);
});
window.addEventListener("beforeunload", (event) => {
  if (warning) event.preventDefault(); // the browser then asks
});

export function navigate(path: string) {
  if (!mayLeave()) return;
  window.history.pushState(null, "", path);
  current = path;
  tell();
}

/** Goes on to another address at once. The one before does not stay in the browser's history. */
export function GoTo({ path }: { path: string }) {
  useEffect(() => {
    window.history.replaceState(null, "", path);
    current = path;
    tell();
  }, [path]);
  return null;
}

export function usePath(): string {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => window.location.pathname,
  );
}

/** Asks before the page is left, as long as there is a text. Returns a function to stop it at once. */
export function useLeaveWarning(text: string | undefined): () => void {
  useEffect(() => {
    warning = text;
    return () => {
      warning = undefined;
    };
  }, [text]);
  return () => {
    warning = undefined;
  };
}

export function Link({
  href,
  ...rest
}: AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) {
  return (
    <a
      href={href}
      onClick={(event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey) return; // new tab or window
        event.preventDefault();
        navigate(href);
      }}
      {...rest}
    />
  );
}
