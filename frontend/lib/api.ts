export type FormatInfo = {
  format_id: string;
  ext: string | null;
  resolution: string | null;
  height: number | null;
  fps: number | null;
  vcodec: string | null;
  acodec: string | null;
  filesize: number | null;
  tbr: number | null;
  kind: "video" | "audio" | "video+audio";
};

export type ExtractResult = {
  title: string;
  webpage_url: string;
  thumbnail: string | null;
  duration: number | null;
  uploader: string | null;
  platform: string | null;
  is_live: boolean;
  formats: FormatInfo[];
};

export type Headers_ = Record<string, string>;

async function request(input: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch {
    throw new Error("ارتباط با سرور برقرار نشد");
  }
}

export async function extract(url: string, headers: Headers_ = {}): Promise<ExtractResult> {
  const res = await request("/api/extract", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url, headers }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(data?.detail?.message || "خطا در ارتباط با سرور");
  }
  return data as ExtractResult;
}

export function formatDuration(sec: number | null): string {
  if (!sec) return "—";
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = Math.floor(sec % 60);
  const mm = String(m).padStart(2, "0");
  const ss = String(s).padStart(2, "0");
  return h ? `${h}:${mm}:${ss}` : `${m}:${ss}`;
}

export function formatSize(bytes: number | null): string {
  if (!bytes) return "نامشخص";
  const mb = bytes / 1024 / 1024;
  return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${mb.toFixed(1)} MB`;
}


export type JobView = {
  id: string;
  status:
    | "queued"
    | "downloading"
    | "merging"
    | "converting"
    | "done"
    | "failed"
    | "cancelled"
    | "not_found";
  progress: number;
  speed: number | null;
  eta: number | null;
  stream: number | null;
  error: string | null;
  filename: string | null;
  file_size: number | null;
  download_url: string | null;
};

export function isFinished(status: JobView["status"]): boolean {
  return ["done", "failed", "cancelled", "not_found"].includes(status);
}

export async function createJob(
  url: string,
  mode: "video" | "audio",
  maxHeight: number | null,
  headers: Headers_ = {}
): Promise<string> {
  const res = await request("/api/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url, mode, max_height: maxHeight, headers }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.detail?.message || "ساخت کار ناموفق بود");
  return data.id as string;
}

export async function getJob(id: string): Promise<JobView> {
  const res = await fetch(`/api/jobs/${id}`);
  if (res.status === 404) {
    return {
      id, status: "not_found", progress: 0, speed: null, eta: null, stream: null,
      error: null, filename: null, file_size: null, download_url: null,
    };
  }
  if (!res.ok) throw new Error("خطا در دریافت وضعیت");
  return (await res.json()) as JobView;
}

export async function cancelJob(id: string): Promise<void> {
  await fetch(`/api/jobs/${id}`, { method: "DELETE" });
}