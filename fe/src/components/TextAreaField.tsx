import { useId, type Ref, type TextareaHTMLAttributes } from "react";

interface TextAreaFieldProps extends Omit<
  TextareaHTMLAttributes<HTMLTextAreaElement>,
  "id"
> {
  label: string;
  error?: string;
  hint?: string;
  /** Shows "123 / 1000" under the field. */
  maxLength?: number;
  ref?: Ref<HTMLTextAreaElement>;
}

/** A labelled multi-line field, wired up like TextField. */
export function TextAreaField({
  label,
  error,
  hint,
  maxLength,
  value,
  ref,
  ...rest
}: TextAreaFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy =
    [hint ? hintId : "", error ? errorId : ""].filter(Boolean).join(" ") ||
    undefined;
  const length = typeof value === "string" ? value.length : 0;

  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <textarea
        {...rest}
        ref={ref}
        id={id}
        value={value}
        maxLength={maxLength}
        className="field__input field__input--area"
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
      />
      <div className="field__row">
        <div>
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
        {maxLength !== undefined && (
          <p className="field__hint field__count">
            {length} / {maxLength}
          </p>
        )}
      </div>
    </div>
  );
}
