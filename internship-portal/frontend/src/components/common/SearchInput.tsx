import clsx from "clsx";
import { Search, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { controlClasses } from "@/components/ui/Input";

export interface SearchInputProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  label: string;
  className?: string;
  debounceMs?: number;
}

/** Debounced search box; keeps a local draft so typing stays responsive. */
export function SearchInput({ value, onChange, placeholder, label, className, debounceMs = 300 }: SearchInputProps) {
  const [draft, setDraft] = useState(value);
  const lastSent = useRef(value);
  const onChangeRef = useRef(onChange);
  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(() => {
    if (value !== lastSent.current) {
      lastSent.current = value;
      setDraft(value);
    }
  }, [value]);

  useEffect(() => {
    if (draft === lastSent.current) return;
    const handle = window.setTimeout(() => {
      lastSent.current = draft;
      onChangeRef.current(draft);
    }, debounceMs);
    return () => window.clearTimeout(handle);
  }, [draft, debounceMs]);

  return (
    <div className={clsx("relative min-w-0", className)}>
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-zinc-400" aria-hidden="true" />
      <input
        type="search"
        aria-label={label}
        value={draft}
        placeholder={placeholder}
        onChange={(e) => setDraft(e.target.value)}
        className={clsx(controlClasses, "h-9 pr-8 pl-9 [&::-webkit-search-cancel-button]:hidden")}
      />
      {draft && (
        <button
          type="button"
          onClick={() => {
            setDraft("");
            lastSent.current = "";
            onChangeRef.current("");
          }}
          aria-label="Clear search"
          className="absolute top-1/2 right-2 -translate-y-1/2 rounded p-0.5 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
