/**
 * What the backend accepts for attachments (see POST /api/files/postfile).
 * Checking here gives instant feedback; the server still checks everything.
 */
export const ALLOWED_EXTENSIONS = [
  ".jpg",
  ".jpeg",
  ".png",
  ".gif",
  ".webp",
  ".pdf",
  ".mp4",
  ".webm",
  ".mov",
];
export const ACCEPT_ATTRIBUTE = ALLOWED_EXTENSIONS.join(",");
export const MAX_FILE_MB = 100; // the backend's default limit
export const MAX_FILES = 10; // per ticket

export const ALLOWED_TYPES_TEXT =
  "Images (JPG, PNG, GIF, WebP), PDF or video (MP4, WebM, MOV)";

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function validateFile(file: File): string | undefined {
  const dot = file.name.lastIndexOf(".");
  const extension = dot === -1 ? "" : file.name.slice(dot).toLowerCase();
  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    return "This type of file is not allowed.";
  }
  if (file.size === 0) return "The file is empty.";
  if (file.size > MAX_FILE_MB * 1024 * 1024) {
    return `The file is larger than ${MAX_FILE_MB} MB.`;
  }
  return undefined;
}
