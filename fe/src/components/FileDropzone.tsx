import { useId, useState, type ChangeEvent, type DragEvent } from "react";
import {
  ACCEPT_ATTRIBUTE,
  ALLOWED_TYPES_TEXT,
  MAX_FILES,
  MAX_FILE_MB,
} from "../lib/files";

interface FileDropzoneProps {
  onFiles: (files: File[]) => void;
  disabled?: boolean;
}

/**
 * Pick files with the button (works with the keyboard and on phones) or drop
 * them on the box. The real file input stays in the page, just hidden.
 */
export function FileDropzone({ onFiles, disabled = false }: FileDropzoneProps) {
  const inputId = useId();
  const hintId = `${inputId}-hint`;
  const [dragging, setDragging] = useState(false);

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = ""; // lets the same file be chosen again later
    if (files.length > 0) onFiles(files);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    const files = Array.from(event.dataTransfer.files);
    if (files.length > 0) onFiles(files);
  }

  return (
    <div
      className={`dropzone${dragging ? " dropzone--active" : ""}${
        disabled ? " dropzone--disabled" : ""
      }`}
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
    >
      <input
        id={inputId}
        className="dropzone__input"
        type="file"
        multiple
        accept={ACCEPT_ATTRIBUTE}
        disabled={disabled}
        onChange={handleChange}
        aria-describedby={hintId}
      />
      <label htmlFor={inputId} className="btn btn--outline dropzone__button">
        Choose files
      </label>
      <p className="dropzone__text">or drag and drop them here</p>
      <p id={hintId} className="field__hint">
        {ALLOWED_TYPES_TEXT}. Up to {MAX_FILES} files, {MAX_FILE_MB} MB each.
      </p>
    </div>
  );
}
