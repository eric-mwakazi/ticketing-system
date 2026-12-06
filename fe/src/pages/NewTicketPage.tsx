import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listAssignable, type Assignable } from "../api/directory";
import { uploadFile } from "../api/files";
import { ApiError } from "../api/client";
import { createTicket } from "../api/tickets";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { FileDropzone } from "../components/FileDropzone";
import { Stepper } from "../components/Stepper";
import { SelectField } from "../components/SelectField";
import { TextAreaField } from "../components/TextAreaField";
import { TextField } from "../components/TextField";
import { formatSize, MAX_FILES, validateFile } from "../lib/files";

const STEPS = ["Details", "Files", "Review"];
const TITLE_MAX = 200;
const DESCRIPTION_MAX = 10000;

interface Attachment {
  id: number;
  file: File;
  status: "uploading" | "done" | "error";
  url?: string;
  error?: string;
}

type Field = "title" | "description";

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

/** Raise a ticket in three steps: what is wrong, any files, then review. */
export function NewTicketPage() {
  const { token } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [people, setPeople] = useState<Assignable[]>([]);
  // "" means: not sure, let an admin decide (the ticket stays pending).
  const [assignedTo, setAssignedTo] = useState("");
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [files, setFiles] = useState<Attachment[]>([]);
  const [fileProblems, setFileProblems] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const titleRef = useRef<HTMLInputElement>(null);
  const descriptionRef = useRef<HTMLTextAreaElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const nextFileId = useRef(0);
  const firstRender = useRef(true);

  // Move focus to the step's heading when the step changes, so screen reader
  // users hear where they are. Not on first load, to avoid stealing focus.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    headingRef.current?.focus();
  }, [step]);

  // The list is a convenience: if it fails the ticket can still be sent
  // without choosing anyone.
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    listAssignable(token)
      .then((list) => {
        if (!cancelled) setPeople(list);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [token]);

  const chosen = people.find((p) => String(p.id) === assignedTo);
  const personOptions = people.map((p) => ({
    value: p.id,
    label: p.role === "admin" ? `${p.name} (admin)` : p.name,
  }));

  const uploading = files.some((f) => f.status === "uploading");
  const failed = files.filter((f) => f.status === "error");
  const uploaded = files.filter((f) => f.status === "done");

  // ---------------------------------------------------------------- files
  function patchFile(id: number, patch: Partial<Attachment>) {
    setFiles((current) =>
      current.map((f) => (f.id === id ? { ...f, ...patch } : f)),
    );
  }

  function startUpload(item: Attachment) {
    if (!token) return;
    uploadFile(token, item.file)
      .then((result) =>
        patchFile(item.id, {
          status: "done",
          url: result.url,
          error: undefined,
        }),
      )
      .catch((error: unknown) =>
        patchFile(item.id, { status: "error", error: messageOf(error) }),
      );
  }

  function addFiles(chosen: File[]) {
    const room = MAX_FILES - files.length;
    const accepted: Attachment[] = [];
    const problems: string[] = [];
    for (const file of chosen) {
      const problem = validateFile(file);
      if (problem) {
        problems.push(`${file.name}: ${problem}`);
      } else if (accepted.length >= room) {
        problems.push(
          `${file.name}: a ticket can have at most ${MAX_FILES} files.`,
        );
      } else {
        accepted.push({
          id: nextFileId.current++,
          file,
          status: "uploading",
        });
      }
    }
    setFileProblems(problems);
    if (accepted.length === 0) return;
    setFiles((current) => [...current, ...accepted]);
    accepted.forEach(startUpload);
  }

  function retry(item: Attachment) {
    patchFile(item.id, { status: "uploading", error: undefined });
    startUpload(item);
  }

  function remove(id: number) {
    setFiles((current) => current.filter((f) => f.id !== id));
  }

  // ---------------------------------------------------------------- steps
  function goToFiles(event: FormEvent) {
    event.preventDefault();
    const found: Partial<Record<Field, string>> = {};
    if (!title.trim()) found.title = "Give the ticket a short title.";
    else if (title.trim().length > TITLE_MAX)
      found.title = `Use ${TITLE_MAX} characters or fewer.`;
    if (!description.trim()) found.description = "Describe what is wrong.";
    setErrors(found);
    if (found.title) return titleRef.current?.focus();
    if (found.description) return descriptionRef.current?.focus();
    setStep(1);
  }

  function goToReview() {
    setStep(2);
  }

  async function submit() {
    if (!token) return;
    setSubmitError(null);
    setSubmitting(true);
    try {
      const ticket = await createTicket(token, {
        title: title.trim(),
        description: description.trim(),
        attachments: uploaded.flatMap((f) => (f.url ? [f.url] : [])),
        ...(chosen ? { assigned_to_id: chosen.id } : {}),
      });
      navigate("/", {
        replace: true,
        state: {
          notice: chosen
            ? `Ticket #${ticket.id} is created and assigned to ${chosen.name}.`
            : `Ticket #${ticket.id} is created. An admin will assign it to a team shortly.`,
        },
      });
    } catch (error) {
      setSubmitting(false);
      if (
        error instanceof ApiError &&
        (error.fieldErrors["title"] || error.fieldErrors["description"])
      ) {
        // The server rejected the text: go back so it can be fixed.
        setErrors({
          title: error.fieldErrors["title"],
          description: error.fieldErrors["description"],
        });
        setStep(0);
      } else {
        setSubmitError(messageOf(error));
      }
    }
  }

  return (
    <div className="page page--narrow">
      <div className="page__header">
        <div>
          <h1 className="page__title">New ticket</h1>
          <p className="page__lede">
            Tell us what's wrong and we'll take it from there.
          </p>
        </div>
        <Link to="/" className="link">
          Cancel
        </Link>
      </div>

      <div className="wizard">
        <Stepper steps={STEPS} current={step} />

        {step === 0 && (
          <form className="wizard__panel" onSubmit={goToFiles} noValidate>
            <h2 className="wizard__heading" ref={headingRef} tabIndex={-1}>
              What's the problem?
            </h2>
            <TextField
              ref={titleRef}
              label="Title"
              name="title"
              value={title}
              maxLength={TITLE_MAX + 50}
              onChange={(event) => setTitle(event.target.value)}
              hint="A short summary, like “Printer on floor 2 is jammed”."
              error={errors.title}
            />
            <TextAreaField
              ref={descriptionRef}
              label="Description"
              name="description"
              rows={7}
              value={description}
              maxLength={DESCRIPTION_MAX}
              onChange={(event) => setDescription(event.target.value)}
              hint="What happened, what you expected, and anything you tried."
              error={errors.description}
            />
            {personOptions.length > 0 && (
              <SelectField
                label="Assign to (optional)"
                name="assigned-to"
                value={assignedTo}
                placeholder="Not sure? Let an admin decide"
                options={personOptions}
                onChange={(event) => setAssignedTo(event.target.value)}
                hint="Pick the person who should handle it, or an admin if you are unsure. Admins are listed first."
              />
            )}
            <div className="wizard__actions">
              <Link to="/" className="btn btn--outline">
                Cancel
              </Link>
              <Button type="submit">Next: add files</Button>
            </div>
          </form>
        )}

        {step === 1 && (
          <section className="wizard__panel" aria-labelledby="files-heading">
            <h2
              id="files-heading"
              className="wizard__heading"
              ref={headingRef}
              tabIndex={-1}
            >
              Add files <span className="wizard__optional">(optional)</span>
            </h2>
            <p className="page__lede">
              Screenshots, documents or short videos help us fix things faster.
            </p>

            <FileDropzone
              onFiles={addFiles}
              disabled={files.length >= MAX_FILES}
            />

            {fileProblems.length > 0 && (
              <Alert kind="error">
                <p>These files were not added:</p>
                <ul className="problems">
                  {fileProblems.map((problem) => (
                    <li key={problem}>{problem}</li>
                  ))}
                </ul>
              </Alert>
            )}

            {files.length > 0 && (
              <ul className="files" aria-label="Attached files">
                {files.map((item) => (
                  <li key={item.id} className="file">
                    <div className="file__info">
                      <span className="file__name">{item.file.name}</span>
                      <span className="file__meta">
                        {formatSize(item.file.size)}
                        {" · "}
                        {item.status === "uploading" && "Uploading…"}
                        {item.status === "done" && "Uploaded"}
                        {item.status === "error" && (
                          <span className="file__error">
                            Failed: {item.error}
                          </span>
                        )}
                      </span>
                    </div>
                    <div className="file__actions">
                      {item.status === "uploading" && (
                        <span
                          className="spinner spinner--dark"
                          role="status"
                          aria-label={`Uploading ${item.file.name}`}
                        />
                      )}
                      {item.status === "error" && (
                        <button
                          type="button"
                          className="file__button"
                          onClick={() => retry(item)}
                        >
                          Retry
                          <span className="sr-only"> {item.file.name}</span>
                        </button>
                      )}
                      <button
                        type="button"
                        className="file__button"
                        onClick={() => remove(item.id)}
                      >
                        Remove
                        <span className="sr-only"> {item.file.name}</span>
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}

            {(uploading || failed.length > 0) && (
              <p className="field__hint" role="status">
                {uploading
                  ? "Waiting for uploads to finish…"
                  : "Retry or remove the files that failed to continue."}
              </p>
            )}

            <div className="wizard__actions">
              <Button variant="outline" onClick={() => setStep(0)}>
                Back
              </Button>
              <Button
                onClick={goToReview}
                disabled={uploading || failed.length > 0}
              >
                Next: review
              </Button>
            </div>
          </section>
        )}

        {step === 2 && (
          <section className="wizard__panel" aria-labelledby="review-heading">
            <h2
              id="review-heading"
              className="wizard__heading"
              ref={headingRef}
              tabIndex={-1}
            >
              Check and send
            </h2>

            {submitError && <Alert kind="error">{submitError}</Alert>}

            <dl className="summary">
              <div className="summary__row">
                <dt>Title</dt>
                <dd>{title.trim()}</dd>
              </div>
              <div className="summary__row">
                <dt>Description</dt>
                <dd className="summary__text">{description.trim()}</dd>
              </div>
              <div className="summary__row">
                <dt>Assigned to</dt>
                <dd>{chosen ? chosen.name : "An admin will decide"}</dd>
              </div>
              <div className="summary__row">
                <dt>Files</dt>
                <dd>
                  {uploaded.length === 0 ? (
                    "None"
                  ) : (
                    <ul className="summary__files">
                      {uploaded.map((f) => (
                        <li key={f.id}>
                          {f.file.name}{" "}
                          <span className="file__meta">
                            ({formatSize(f.file.size)})
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </dd>
              </div>
            </dl>
            <p className="field__hint">
              {chosen ? (
                <>
                  Your ticket goes straight to <strong>{chosen.name}</strong>{" "}
                  and starts as <strong>To do</strong>. An admin can still move
                  it to a team.
                </>
              ) : (
                <>
                  Your ticket starts as <strong>Pending</strong>. An admin will
                  assign it to a team and a person.
                </>
              )}
            </p>

            <div className="wizard__actions">
              <Button
                variant="outline"
                onClick={() => setStep(1)}
                disabled={submitting}
              >
                Back
              </Button>
              <Button
                onClick={submit}
                loading={submitting}
                loadingLabel="Sending…"
              >
                Submit ticket
              </Button>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
