"use client";

import { useId, useState, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";

interface FieldShell {
  label: string;
  hint?: ReactNode;
  error?: string;
}

function Shell({ id, label, hint, error, children }: FieldShell & { id: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="text-[15px] font-medium text-ivory">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} className="flex items-start gap-2 text-[14px] text-red">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"
            aria-hidden="true" className="mt-[3px] h-3.5 w-3.5 flex-none">
            <path d="M12 7v6m0 4v.5M12 2.5l10 18H2l10-18z" />
          </svg>
          {error}
        </p>
      ) : (
        hint && <p id={`${id}-hint`} className="text-[14px] leading-relaxed text-muted">{hint}</p>
      )}
    </div>
  );
}

const described = (id: string, hint?: ReactNode, error?: string) =>
  error ? `${id}-error` : hint ? `${id}-hint` : undefined;

export function TextField({
  label, hint, error, className = "", ...rest
}: FieldShell & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <Shell id={id} label={label} hint={hint} error={error}>
      <input id={id} aria-invalid={error ? true : undefined} aria-describedby={described(id, hint, error)}
        className={`control ${className}`} {...rest} />
    </Shell>
  );
}

export function PasswordField({
  label, hint, error, ...rest
}: FieldShell & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  const [visible, setVisible] = useState(false);
  return (
    <Shell id={id} label={label} hint={hint} error={error}>
      <div className="relative">
        <input id={id} type={visible ? "text" : "password"} aria-invalid={error ? true : undefined}
          aria-describedby={described(id, hint, error)} className="control pr-[76px]" {...rest} />
        <button type="button" onClick={() => setVisible((v) => !v)} aria-pressed={visible}
          aria-label={visible ? "Hide password" : "Show password"}
          className="absolute inset-y-0 right-0 min-w-[64px] px-3 text-[14px] font-medium text-muted hover:text-lime">
          {visible ? "Hide" : "Show"}
        </button>
      </div>
    </Shell>
  );
}

/** Rupee amount typed as text ("1,50,000"); the page converts it to paise with parseRupees. */
export function MoneyField({
  label, hint, error, ...rest
}: FieldShell & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <Shell id={id} label={label} hint={hint} error={error}>
      <div className="relative">
        <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 left-0 flex w-10 items-center justify-center text-[16px] text-muted">
          ₹
        </span>
        <input id={id} inputMode="decimal" autoComplete="off" aria-invalid={error ? true : undefined}
          aria-describedby={described(id, hint, error)} className="control num pl-10" {...rest} />
      </div>
    </Shell>
  );
}

export function NumberField({
  label, hint, error, suffix, ...rest
}: FieldShell & InputHTMLAttributes<HTMLInputElement> & { suffix?: string }) {
  const id = useId();
  return (
    <Shell id={id} label={label} hint={hint} error={error}>
      <div className="relative">
        <input id={id} inputMode="numeric" autoComplete="off" aria-invalid={error ? true : undefined}
          aria-describedby={described(id, hint, error)} className={`control num ${suffix ? "pr-16" : ""}`} {...rest} />
        {suffix && (
          <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-3.5 text-[14px] text-muted">
            {suffix}
          </span>
        )}
      </div>
    </Shell>
  );
}

export function SelectField({
  label, hint, error, options, placeholder, ...rest
}: FieldShell & SelectHTMLAttributes<HTMLSelectElement> & {
  options: { value: string; label: string }[];
  placeholder?: string;
}) {
  const id = useId();
  return (
    <Shell id={id} label={label} hint={hint} error={error}>
      <select id={id} aria-invalid={error ? true : undefined} aria-describedby={described(id, hint, error)}
        className="control" {...rest}>
        {placeholder && <option value="">{placeholder}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>{option.label}</option>
        ))}
      </select>
    </Shell>
  );
}

export function Checkbox({
  children, error, ...rest
}: { children: ReactNode; error?: string } & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-start gap-3">
        <input id={id} type="checkbox" aria-invalid={error ? true : undefined}
          className="mt-[3px] h-5 w-5 flex-none cursor-pointer appearance-none border border-line-strong bg-ink checked:border-lime checked:bg-lime checked:bg-[url('data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%2020%2020%27%20fill=%27none%27%20stroke=%27%23070807%27%20stroke-width=%272.5%27%3E%3Cpath%20d=%27M4.5%2010.5l3.5%203.5%207.5-8%27/%3E%3C/svg%3E')]"
          {...rest} />
        <label htmlFor={id} className="cursor-pointer text-[15px] leading-relaxed text-muted">{children}</label>
      </div>
      {error && <p className="text-[14px] text-red">{error}</p>}
    </div>
  );
}

/** Two-option choice drawn as a segmented control (used for loan duration, on/off settings). */
export function Choice<T extends string>({
  label, hint, value, onChange, options,
}: {
  label: string;
  hint?: ReactNode;
  value: T;
  onChange: (value: T) => void;
  options: { value: T; label: string }[];
}) {
  const id = useId();
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-2 text-[15px] font-medium text-ivory">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => {
          const checked = option.value === value;
          return (
            <label key={option.value}
              className={`flex min-h-[48px] cursor-pointer items-center gap-2.5 border px-4 text-[15px] font-medium has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-lime ${
                checked ? "border-lime bg-lime text-ink" : "border-line-strong text-ivory hover:border-ivory"}`}>
              <input type="radio" name={id} value={option.value} checked={checked}
                onChange={() => onChange(option.value)} className="sr-only" />
              {option.label}
            </label>
          );
        })}
      </div>
      {hint && <p className="text-[14px] leading-relaxed text-muted">{hint}</p>}
    </fieldset>
  );
}
