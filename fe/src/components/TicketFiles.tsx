import { useState } from "react";
import { ApiError } from "../api/client";
import { getFileLink, uploadFile } from "../api/files";
import { setTicketAttachments, type TicketDetail } from "../api/tickets";
import { useAuth } from "../auth/AuthContext";
import { MAX_FILES, validateFile } from "../lib/files";
import { openInNewTab } from "../lib/openFile";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { FileDropzone } from "./FileDropzone";

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

function fileLabel(url: string, index: number): string {
  const extension = url.split("?")[0]?.split(".").pop()?.toUpperCase();
  return `Attachment ${index + 1}${extension && extension.length <= 5 ? ` · ${extension}` : ""}`;
}

interface TicketFilesProps {
  ticket: TicketDetail;
  /** The creator can add files (they must be their own uploads). */
  canAdd: boolean;
  /** The creator or an admin can remove files. */
  canRemove: boolean;
  onChanged: (ticket: TicketDetail, message: string) => void;
}

/** A ticket's files: open them, and add or remove some while it is open. */
export function TicketFiles({
  ticket,
  canAdd,
  canRemove,
  onChanged,
}: TicketFilesProps) {
  const { token } = useAuth();
  const [opening, setOpening] = useState<number | null>(null);
  const [uploading, setUploading] = useState(0);
  const [removing, setRemoving] = useState<string | null>(null);
  const [confirmRemove, setConfirmRemove] = useState<string | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  const files = ticket.attachments;
  const busy = uploading > 0 || removing !== null;
  const room = MAX_FILES - files.length;

  async function open(url: string, index: number) {
    if (!token) return;
    setError(null);
    setOpening(index);
    try {
      await openInNewTab(() => getFileLink(token, url));
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setOpening(null);
    }
  }

  async function add(picked: File[]) {
    if (!token) return;
    setError(null);
    const found: string[] = [];
    const accepted: File[] = [];
    for (const file of picked) {
      const problem = validateFile(file);
      if (problem) found.push(`${file.name}: ${problem}`);
      else if (accepted.length >= room) {
        found.push(
          `${file.name}: a ticket can have at most ${MAX_FILES} files.`,
        );
      } else accepted.push(file);
    }
    setProblems(found);
    if (accepted.length === 0) return;

    setUploading(accepted.length);
    try {
      // Upload first; the ticket only changes once every file is stored.
      const uploaded = await Promise.all(
        accepted.map((file) => uploadFile(token, file)),
      );
      const updated = await setTicketAttachments(token, ticket.id, [
        ...files,
        ...uploaded.map((u) => u.url),
      ]);
      onChanged(
        updated,
        accepted.length === 1
          ? "File added."
          : `${accepted.length} files added.`,
      );
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setUploading(0);
    }
  }

  async function remove(url: string) {
    if (!token) return;
    setError(null);
    setRemoving(url);
    try {
      const updated = await setTicketAttachments(
        token,
        ticket.id,
        files.filter((f) => f !== url),
      );
      setConfirmRemove(null);
      onChanged(updated, "File removed.");
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setRemoving(null);
    }
  }

  if (files.length === 0 && !canAdd) return null;

  return (
    <>
      <h3 className="panel__subtitle">Files</h3>
      {error && <Alert kind="error">{error}</Alert>}

      {files.length === 0 ? (
        <p className="panel__empty">No files yet.</p>
      ) : (
        <ul className="attachments">
          {files.map((url, index) => (
            <li key={url} className="attachment">
              <span>{fileLabel(url, index)}</span>
              {confirmRemove === url ? (
                <span className="attachment__actions" role="group">
                  <span className="field__hint">Remove this file?</span>
                  <Button
                    onClick={() => remove(url)}
                    loading={removing === url}
                    loadingLabel="Removing…"
                  >
                    Yes, remove
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => setConfirmRemove(null)}
                    disabled={removing === url}
                  >
                    Keep
                  </Button>
                </span>
              ) : (
                <span className="attachment__actions">
                  <Button
                    variant="outline"
                    onClick={() => open(url, index)}
                    loading={opening === index}
                    loadingLabel="Opening…"
                  >
                    Open
                    <span className="sr-only"> {fileLabel(url, index)}</span>
                  </Button>
                  {canRemove && (
                    <button
                      type="button"
                      className="linkbutton linkbutton--danger"
                      onClick={() => setConfirmRemove(url)}
                      disabled={busy}
                    >
                      Remove
                      <span className="sr-only"> {fileLabel(url, index)}</span>
                    </button>
                  )}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}

      {canAdd && (
        <div className="ticket-files__add">
          {uploading > 0 ? (
            <p className="state" role="status">
              <span className="spinner spinner--dark" aria-hidden="true" />
              Uploading {uploading} {uploading === 1 ? "file" : "files"}…
            </p>
          ) : (
            <FileDropzone onFiles={add} disabled={busy || room <= 0} />
          )}
          {room <= 0 && (
            <p className="field__hint">
              This ticket has {MAX_FILES} files, the most allowed. Remove one to
              add another.
            </p>
          )}
          {problems.length > 0 && (
            <Alert kind="error">
              <p>These files were not added:</p>
              <ul className="problems">
                {problems.map((problem) => (
                  <li key={problem}>{problem}</li>
                ))}
              </ul>
            </Alert>
          )}
        </div>
      )}
    </>
  );
}
