import type { AlertItem, FileItem } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
  });

  if (!response.ok) {
    throw new Error(`Запрос завершился ошибкой (${response.status})`);
  }

  return response.json() as Promise<T>;
}

export function getFiles(): Promise<FileItem[]> {
  return request<FileItem[]>("/files");
}

export function getAlerts(): Promise<AlertItem[]> {
  return request<AlertItem[]>("/alerts");
}

export function uploadFile(title: string, file: File): Promise<FileItem> {
  const formData = new FormData();
  formData.append("title", title);
  formData.append("file", file);

  return request<FileItem>("/files", {
    method: "POST",
    body: formData,
  });
}

export function getDownloadUrl(fileId: string): string {
  return `${API_BASE}/files/${fileId}/download`;
}
