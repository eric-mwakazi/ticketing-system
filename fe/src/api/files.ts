import { request } from "./client";

export interface UploadedFile {
  /** Where the file is stored. Put this in a ticket's `attachments`. */
  url: string;
  contentType: string;
  size: number;
}

export function uploadFile(token: string, file: File): Promise<UploadedFile> {
  const form = new FormData();
  form.append("file", file);
  return request<UploadedFile>("/api/files/postfile", {
    method: "POST",
    body: form,
    token,
  });
}

/**
 * A short-lived link that opens an uploaded file in the browser. The file
 * itself is private, so every view asks the backend for a fresh link.
 */
export async function getFileLink(token: string, url: string): Promise<string> {
  const data = await request<{ sasUrl: string }>("/api/files/getsaskey", {
    method: "POST",
    body: { url },
    token,
  });
  return data.sasUrl;
}
