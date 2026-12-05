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
