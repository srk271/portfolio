import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";

type Primitive = string | number | boolean | string[];
export type UrlDefaults = Record<string, Primitive>;

type Widen<T> = {
  [K in keyof T]: T[K] extends readonly string[]
    ? string[]
    : T[K] extends string
      ? string
      : T[K] extends number
        ? number
        : T[K] extends boolean
          ? boolean
          : never;
};

function sameArray(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((v, i) => v === b[i]);
}

function parseValue(raw: string | null, fallback: Primitive): Primitive {
  if (raw === null) return fallback;
  if (Array.isArray(fallback)) return raw === "" ? [] : raw.split(",").filter(Boolean);
  if (typeof fallback === "number") {
    const n = Number(raw);
    return Number.isFinite(n) ? n : fallback;
  }
  if (typeof fallback === "boolean") {
    if (raw === "true") return true;
    if (raw === "false") return false;
    return fallback;
  }
  return raw;
}

function isDefault(value: Primitive, fallback: Primitive): boolean {
  if (Array.isArray(value) && Array.isArray(fallback)) return sameArray(value, fallback);
  return value === fallback;
}

export interface SetUrlStateOptions {
  /** Replace the history entry instead of pushing (used while typing in search boxes). */
  replace?: boolean;
}

/**
 * Keeps filters / sort / page in the URL query string (ARCHITECTURE.md §5.1) so back/forward
 * and reload work. Values equal to their default are removed from the URL. Changing any key
 * other than `page` resets `page` to its default.
 */
export function useUrlState<D extends UrlDefaults>(defaults: D, prefix = "") {
  const [searchParams, setSearchParams] = useSearchParams();
  // Callers pass inline objects; key on the serialised value so identity changes don't matter.
  const defaultsKey = JSON.stringify(defaults);
  const defs = useMemo(() => JSON.parse(defaultsKey) as D, [defaultsKey]);

  const state = useMemo(() => {
    const out: Record<string, Primitive> = {};
    for (const [key, fallback] of Object.entries(defs)) {
      out[key] = parseValue(searchParams.get(prefix + key), fallback);
    }
    return out as Widen<D>;
  }, [searchParams, defs, prefix]);

  const setState = useCallback(
    (patch: Partial<Widen<D>>, options: SetUrlStateOptions = {}) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          for (const [key, value] of Object.entries(patch) as [string, Primitive | undefined][]) {
            if (value === undefined || !(key in defs)) continue;
            const fallback = defs[key];
            if (isDefault(value, fallback)) {
              next.delete(prefix + key);
            } else if (Array.isArray(value)) {
              next.set(prefix + key, value.join(","));
            } else {
              next.set(prefix + key, String(value));
            }
          }
          if ("page" in defs && !("page" in patch)) next.delete(prefix + "page");
          return next;
        },
        { replace: options.replace ?? false },
      );
    },
    [setSearchParams, prefix, defs],
  );

  const reset = useCallback(() => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        for (const key of Object.keys(defs)) next.delete(prefix + key);
        return next;
      },
      { replace: false },
    );
  }, [setSearchParams, prefix, defs]);

  /** True when any filter other than page/sort differs from its default. */
  const isFiltered = useMemo(
    () =>
      Object.entries(state as Record<string, Primitive>).some(
        ([key, value]) => key !== "page" && key !== "sort" && !isDefault(value, defs[key]),
      ),
    [state, defs],
  );

  /** Number of non-default filters other than page, sort and the search box (for "Filters (n)" badges). */
  const activeCount = useMemo(
    () =>
      Object.entries(state as Record<string, Primitive>).filter(
        ([key, value]) => key !== "page" && key !== "sort" && key !== "q" && !isDefault(value, defs[key]),
      ).length,
    [state, defs],
  );

  return { state, setState, reset, isFiltered, activeCount };
}
