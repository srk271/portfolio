import clsx from "clsx";
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

interface Position {
  top: number;
  left: number;
  placement: "top" | "bottom";
}

export interface TooltipProps {
  content: ReactNode;
  children: ReactNode;
  /** Make the trigger focusable itself (use when the child is not already a link/button). */
  focusable?: boolean;
  className?: string;
}

/**
 * Hover/focus tooltip rendered in a portal with fixed positioning, so it is never clipped by
 * scrolling table containers. Escape dismisses it (WCAG 1.4.13).
 */
export function Tooltip({ content, children, focusable = false, className }: TooltipProps) {
  const id = useId();
  const triggerRef = useRef<HTMLSpanElement>(null);
  const [position, setPosition] = useState<Position | null>(null);

  const show = useCallback(() => {
    const el = triggerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const half = Math.min(160, window.innerWidth / 2 - 8);
    const centre = rect.left + rect.width / 2;
    const left = Math.min(Math.max(centre, half + 8), window.innerWidth - half - 8);
    const placement = rect.top < 120 ? "bottom" : "top";
    setPosition({ left, top: placement === "top" ? rect.top - 8 : rect.bottom + 8, placement });
  }, []);
  const hide = useCallback(() => setPosition(null), []);

  useEffect(() => {
    if (!position) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") hide();
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("scroll", hide, true);
    window.addEventListener("resize", hide);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("scroll", hide, true);
      window.removeEventListener("resize", hide);
    };
  }, [position, hide]);

  if (content === null || content === undefined || content === "") return <>{children}</>;

  return (
    <>
      <span
        ref={triggerRef}
        className={clsx("inline-flex max-w-full", focusable && "rounded-md", className)}
        tabIndex={focusable ? 0 : undefined}
        aria-describedby={position ? id : undefined}
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={hide}
      >
        {children}
      </span>
      {position &&
        createPortal(
          <div
            id={id}
            role="tooltip"
            style={{ top: position.top, left: position.left }}
            className={clsx(
              "pointer-events-none fixed z-[60] w-max max-w-xs -translate-x-1/2 rounded-lg bg-zinc-900 px-3 py-2 text-xs leading-5 text-white shadow-lg",
              "dark:bg-zinc-100 dark:text-zinc-900",
              position.placement === "top" ? "-translate-y-full" : "",
            )}
          >
            {content}
          </div>,
          document.body,
        )}
    </>
  );
}
