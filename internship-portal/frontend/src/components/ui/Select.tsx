import clsx from "clsx";
import { ChevronDown } from "lucide-react";
import { forwardRef, type SelectHTMLAttributes } from "react";
import { controlClasses } from "./Input";

export interface SelectOption<V extends string = string> {
  value: V;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "children" | "size"> {
  options: readonly SelectOption[];
  placeholder?: string;
  size?: "sm" | "md";
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { options, placeholder, className, size = "md", ...rest },
  ref,
) {
  return (
    <div className={clsx("relative min-w-0", className)}>
      <select
        ref={ref}
        className={clsx(controlClasses, "appearance-none truncate pr-8", size === "sm" ? "h-8 pl-2.5 text-xs" : "h-9 pl-3")}
        {...rest}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value} disabled={o.disabled}>
            {o.label}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-zinc-400"
        aria-hidden="true"
      />
    </div>
  );
});

/** Converts a label record (labels.ts) into select options, preserving key order. */
export function optionsFrom<V extends string>(labels: Record<V, string>, only?: readonly V[]): SelectOption<V>[] {
  const keys = (only ?? (Object.keys(labels) as V[])).filter((k) => k in labels);
  return keys.map((value) => ({ value, label: labels[value] }));
}
