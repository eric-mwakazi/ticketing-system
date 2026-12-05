import { useId, type Ref, type SelectHTMLAttributes } from "react";

interface Option {
  value: number;
  label: string;
}

interface SelectFieldProps extends Omit<
  SelectHTMLAttributes<HTMLSelectElement>,
  "id" | "value"
> {
  label: string;
  options: Option[];
  /** The chosen option, or "" for none. */
  value: number | "";
  placeholder: string;
  error?: string;
  hint?: string;
  ref?: Ref<HTMLSelectElement>;
}

/** A labelled dropdown, wired up like TextField. */
export function SelectField({
  label,
  options,
  value,
  placeholder,
  error,
  hint,
  ref,
  ...rest
}: SelectFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy =
    [hint ? hintId : "", error ? errorId : ""].filter(Boolean).join(" ") ||
    undefined;

  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <select
        {...rest}
        ref={ref}
        id={id}
        value={value}
        className="field__input field__input--select"
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
      >
        <option value="">{placeholder}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      {hint && (
        <p id={hintId} className="field__hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="field__error">
          {error}
        </p>
      )}
    </div>
  );
}
