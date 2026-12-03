"use client";

import { forwardRef, useEffect, useRef, useState } from "react";
import { Eye, EyeOff, X } from "lucide-react";
import type { BookingStatus } from "@/lib/types";
import { STATUS_COLOR, STATUS_SHORT } from "@/lib/format";

const cx = (...c: (string | false | undefined)[]) => c.filter(Boolean).join(" ");

/* ---------- Buttons ---------- */

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "ink" | "quiet" | "danger";
  size?: "sm" | "md";
  loading?: boolean;
};

export function Button({ variant = "ink", size = "md", loading, className, children, disabled, ...p }: BtnProps) {
  const styles = {
    primary: "bg-brick text-sheet hover:bg-brick-dark",
    ink: "bg-ink text-sheet hover:bg-black",
    quiet: "border border-line-strong text-ink hover:bg-sheet",
    danger: "border border-brick/40 text-brick hover:bg-brick hover:text-sheet",
  }[variant];
  return (
    <button
      {...p}
      disabled={disabled || loading}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50",
        size === "sm" ? "h-8 px-3 text-[13px]" : "h-10 px-4",
        styles,
        className,
      )}
    >
      {loading && <Spinner className="h-3.5 w-3.5" />}
      {children}
    </button>
  );
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <span
      role="status"
      aria-label="Loading"
      className={cx("inline-block animate-spin rounded-full border-2 border-current border-t-transparent", className)}
    />
  );
}

/* ---------- Form fields ---------- */

const control =
  "w-full rounded-sm border border-line-strong bg-sheet px-3 py-2 text-ink placeholder:text-ink-soft/60 focus:border-ink focus:outline-none disabled:opacity-60";

export const Input = forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...p },
  ref,
) {
  return <input ref={ref} {...p} className={cx(control, "h-10", className)} />;
});

/** An input that ignores spaces, however they arrive (typing, paste, autofill, mobile keyboards).
 *  Use `type="text"` or `"password"`: browsers hide spaces from scripts on `type="email"`. */
export const NoSpaceInput = forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  function NoSpaceInput({ onChange, ...p }, ref) {
    return (
      <Input
        ref={ref}
        autoCapitalize="none"
        spellCheck={false}
        {...p}
        onChange={(e) => {
          const el = e.target;
          if (/\s/.test(el.value)) {
            // Keep the caret where it was instead of letting it jump to the end.
            const caret = el.value.slice(0, el.selectionStart ?? 0).replace(/\s/g, "").length;
            el.value = el.value.replace(/\s/g, "");
            el.setSelectionRange(caret, caret);
          }
          onChange?.(e);
        }}
      />
    );
  },
);

export const PasswordInput = forwardRef<HTMLInputElement, Omit<React.InputHTMLAttributes<HTMLInputElement>, "type">>(
  function PasswordInput({ className, ...p }, ref) {
    const [shown, setShown] = useState(false);
    const Icon = shown ? EyeOff : Eye;
    return (
      <span className="relative block">
        <NoSpaceInput ref={ref} {...p} type={shown ? "text" : "password"} className={cx("pr-11", className)} />
        <button
          type="button"
          onClick={() => setShown((s) => !s)}
          aria-label={shown ? "Hide password" : "Show password"}
          className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-sm text-ink-soft hover:text-ink"
        >
          <Icon size={17} aria-hidden />
        </button>
      </span>
    );
  },
);

export const Textarea = forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function Textarea({ className, ...p }, ref) {
    return <textarea ref={ref} {...p} className={cx(control, "min-h-24 resize-y", className)} />;
  },
);

export const Select = forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(function Select(
  { className, ...p },
  ref,
) {
  return <select ref={ref} {...p} className={cx(control, "h-10 pr-8", className)} />;
});

export function Field({
  label,
  error,
  hint,
  children,
}: {
  label: string;
  error?: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[13px] font-medium text-ink">{label}</span>
      {children}
      {hint && !error && <span className="mt-1 block text-xs text-ink-soft">{hint}</span>}
      {error && (
        <span role="alert" className="mt-1 block text-xs text-brick">
          {error}
        </span>
      )}
    </label>
  );
}

/* ---------- Status ---------- */

export function StatusMark({ status }: { status: BookingStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-[13px]" style={{ color: STATUS_COLOR[status] }}>
      <span className="h-2 w-2 rounded-full" style={{ background: STATUS_COLOR[status] }} />
      {STATUS_SHORT[status]}
    </span>
  );
}

/* ---------- Layout bits ---------- */

export function PageHeader({
  title,
  intro,
  action,
}: {
  title: string;
  intro?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-6">
      <div>
        <h1 className="text-3xl sm:text-4xl">{title}</h1>
        {intro && <p className="mt-2 max-w-xl text-ink-soft">{intro}</p>}
      </div>
      {action}
    </header>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-16 text-ink-soft">
      <Spinner /> <span>{label}…</span>
    </div>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center justify-between gap-4 rounded-sm border border-brick/30 bg-brick/5 px-4 py-3 text-sm text-brick">
      <span>{message}</span>
      {onRetry && (
        <button onClick={onRetry} className="font-medium underline underline-offset-2">
          Try again
        </button>
      )}
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="border border-dashed border-line-strong px-6 py-14 text-center">
      <p className="font-serif text-xl">{title}</p>
      {children && <p className="mx-auto mt-2 max-w-sm text-ink-soft">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Pager({
  page,
  pages,
  total,
  size,
  onChange,
}: {
  page: number;
  pages: number;
  total: number;
  size: number;
  onChange: (p: number) => void;
}) {
  const from = Math.min((page - 1) * size + 1, total);
  const to = Math.min(page * size, total);
  if (pages <= 1) return <p className="num mt-4 text-[13px] text-ink-soft">{total} total</p>;
  return (
    <div className="mt-5 flex items-center justify-between text-[13px] text-ink-soft">
      <span className="num">
        Showing {from}–{to} of {total} · page {page} of {pages}
      </span>
      <div className="flex gap-2">
        <Button variant="quiet" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          Previous
        </Button>
        <Button variant="quiet" size="sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          Next
        </Button>
      </div>
    </div>
  );
}

/** A figure with a small caption, used in place of "stat cards". */
export function Figure({ value, label, tone }: { value: React.ReactNode; label: string; tone?: string }) {
  return (
    <div className="border-l-2 pl-4" style={{ borderColor: tone ?? "var(--color-line-strong)" }}>
      <div className="num font-serif text-3xl leading-none">{value}</div>
      <div className="mt-1.5 text-[13px] text-ink-soft">{label}</div>
    </div>
  );
}

/* ---------- Dialog (native <dialog>: focus trap + Esc for free) ---------- */

export function Dialog({
  open,
  onClose,
  title,
  children,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      className={cx(
        "m-auto w-[calc(100%-2rem)] rounded-sm border border-line-strong bg-sheet p-0 text-ink shadow-[0_20px_60px_-20px_rgba(38,35,30,0.45)] backdrop:bg-ink/40",
        wide ? "max-w-2xl" : "max-w-lg",
      )}
    >
      {open && (
        <div className="max-h-[85vh] overflow-y-auto">
          <div className="flex items-start justify-between border-b border-line px-6 py-4">
            <h2 className="text-xl">{title}</h2>
            <button onClick={onClose} aria-label="Close" className="-mr-2 rounded-sm p-2 text-ink-soft hover:text-ink">
              <X size={18} />
            </button>
          </div>
          <div className="px-6 py-5">{children}</div>
        </div>
      )}
    </dialog>
  );
}
