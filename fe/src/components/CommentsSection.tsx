import { useCallback, useState, type FormEvent } from "react";
import {
  addComment,
  deleteComment,
  listComments,
  updateComment,
  type Comment,
} from "../api/comments";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { usePolling } from "../hooks/usePolling";
import { formatDateTime } from "../lib/dates";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { TextAreaField } from "./TextAreaField";

const REFRESH_MS = 30_000;
const MAX_LENGTH = 5000;

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

interface CommentsSectionProps {
  ticketId: number;
  /** A closed ticket's conversation can be read but not changed. */
  closed: boolean;
}

/** The conversation on a ticket: read it, add to it, edit or delete yours. */
export function CommentsSection({ ticketId, closed }: CommentsSectionProps) {
  const { token, me, isAdmin } = useAuth();
  const [comments, setComments] = useState<Comment[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [draft, setDraft] = useState("");
  const [draftError, setDraftError] = useState<string | undefined>();
  const [posting, setPosting] = useState(false);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editText, setEditText] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const refresh = useCallback(() => {
    if (!token) return;
    listComments(token, ticketId)
      .then((list) => {
        setComments(list);
        setLoadError(null);
      })
      .catch((e: unknown) => setLoadError(messageOf(e)));
  }, [token, ticketId]);

  // Load now and keep the conversation fresh while the tab is open.
  usePolling(refresh, REFRESH_MS, Boolean(token));

  async function post(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    if (!draft.trim()) {
      setDraftError("Write a message first.");
      return;
    }
    setDraftError(undefined);
    setActionError(null);
    setPosting(true);
    try {
      const created = await addComment(token, ticketId, draft.trim());
      setComments((current) => [...(current ?? []), created]);
      setDraft("");
    } catch (e) {
      setActionError(messageOf(e));
    } finally {
      setPosting(false);
    }
  }

  async function saveEdit(comment: Comment) {
    if (!token) return;
    if (!editText.trim()) {
      setActionError("A comment cannot be empty. Delete it instead.");
      return;
    }
    setActionError(null);
    setBusyId(comment.id);
    try {
      const updated = await updateComment(
        token,
        ticketId,
        comment.id,
        editText.trim(),
      );
      setComments((current) =>
        (current ?? []).map((c) => (c.id === updated.id ? updated : c)),
      );
      setEditingId(null);
    } catch (e) {
      setActionError(messageOf(e));
    } finally {
      setBusyId(null);
    }
  }

  async function remove(comment: Comment) {
    if (!token) return;
    setActionError(null);
    setBusyId(comment.id);
    try {
      await deleteComment(token, ticketId, comment.id);
      setComments((current) =>
        (current ?? []).filter((c) => c.id !== comment.id),
      );
      setConfirmDeleteId(null);
    } catch (e) {
      setActionError(messageOf(e));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="panel" aria-labelledby="conversation-heading">
      <h2 id="conversation-heading" className="panel__title">
        Conversation
        {comments && comments.length > 0 && (
          <span className="panel__count">{comments.length}</span>
        )}
      </h2>

      {actionError && <Alert kind="error">{actionError}</Alert>}

      {comments === null && !loadError && (
        <p className="state" role="status">
          <span className="spinner spinner--dark" aria-hidden="true" />
          Loading the conversation…
        </p>
      )}
      {loadError && comments === null && (
        <Alert kind="error">{loadError}</Alert>
      )}
      {comments?.length === 0 && (
        <p className="panel__empty">No messages yet.</p>
      )}

      {comments && comments.length > 0 && (
        <ul className="comments">
          {comments.map((comment) => {
            const mine = comment.author.id === me?.id;
            const editing = editingId === comment.id;
            const busy = busyId === comment.id;
            return (
              <li key={comment.id} className="comment">
                <div className="comment__head">
                  <span className="comment__author">
                    {mine ? "You" : comment.author.name}
                  </span>
                  <time className="comment__time" dateTime={comment.created_at}>
                    {formatDateTime(comment.created_at)}
                  </time>
                  {comment.updated_at !== comment.created_at && (
                    <span className="comment__time">(edited)</span>
                  )}
                </div>

                {editing ? (
                  <div className="comment__edit">
                    <TextAreaField
                      label="Edit your message"
                      rows={4}
                      value={editText}
                      maxLength={MAX_LENGTH}
                      onChange={(event) => setEditText(event.target.value)}
                    />
                    <div className="comment__actions">
                      <Button
                        onClick={() => saveEdit(comment)}
                        loading={busy}
                        loadingLabel="Saving…"
                      >
                        Save
                      </Button>
                      <Button
                        variant="outline"
                        onClick={() => setEditingId(null)}
                        disabled={busy}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <p className="comment__body">{comment.body}</p>
                )}

                {!closed && !editing && (mine || isAdmin) && (
                  <div className="comment__actions">
                    {mine && (
                      <button
                        type="button"
                        className="linkbutton"
                        onClick={() => {
                          setEditingId(comment.id);
                          setEditText(comment.body);
                          setConfirmDeleteId(null);
                        }}
                      >
                        Edit
                        <span className="sr-only"> your message</span>
                      </button>
                    )}
                    {confirmDeleteId === comment.id ? (
                      <span className="comment__confirm">
                        Delete this message?{" "}
                        <button
                          type="button"
                          className="linkbutton linkbutton--danger"
                          onClick={() => remove(comment)}
                          disabled={busy}
                        >
                          Yes, delete
                        </button>{" "}
                        <button
                          type="button"
                          className="linkbutton"
                          onClick={() => setConfirmDeleteId(null)}
                        >
                          Keep it
                        </button>
                      </span>
                    ) : (
                      <button
                        type="button"
                        className="linkbutton linkbutton--danger"
                        onClick={() => setConfirmDeleteId(comment.id)}
                      >
                        Delete
                        <span className="sr-only">
                          {" "}
                          message from {comment.author.name}
                        </span>
                      </button>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {closed ? (
        <p className="panel__empty">
          This ticket is closed, so the conversation is read-only.
        </p>
      ) : (
        <form className="comment-form" onSubmit={post} noValidate>
          <TextAreaField
            label="Add a message"
            name="comment"
            rows={3}
            value={draft}
            maxLength={MAX_LENGTH}
            onChange={(event) => setDraft(event.target.value)}
            error={draftError}
          />
          <Button type="submit" loading={posting} loadingLabel="Sending…">
            Send message
          </Button>
        </form>
      )}
    </section>
  );
}
