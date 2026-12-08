"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  cancelJob,
  createJob,
  formatSize,
  getJob,
  isFinished,
  type ExtractResult,
  type Headers_,
  type JobView,
} from "@/lib/api";

const STATUS_FA: Record<string, string> = {
  queued: "در صف",
  downloading: "در حال دانلود",
  merging: "ادغام تصویر و صدا",
  converting: "تبدیل فرمت",
  done: "آماده‌ی دانلود",
  failed: "ناموفق",
  cancelled: "لغو شد",
  not_found: "کار پیدا نشد",
};

export default function DownloadPanel({
  url,
  headers,
  result,
}: {
  url: string;
  headers: Headers_;
  result: ExtractResult;
}) {
  const heights = useMemo(() => {
    const set = new Set<number>();
    for (const f of result.formats) if (f.kind !== "audio" && f.height) set.add(f.height);
    return Array.from(set).sort((a, b) => b - a);
  }, [result]);

  const [choice, setChoice] = useState("best");
  const [jobId, setJobId] = useState<string | null>(null);
  const [job, setJob] = useState<JobView | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function stop() {
    const ws = wsRef.current;
    wsRef.current = null;
    ws?.close();
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }

  function startPolling(id: string) {
    if (timerRef.current) return;
    timerRef.current = setInterval(async () => {
      try {
        const j = await getJob(id);
        setJob(j);
        if (isFinished(j.status)) stop();
      } catch {
        /* دفعه‌ی بعد دوباره امتحان می‌کنیم */
      }
    }, 2000);
  }

  function track(id: string) {
    stop();
    let ws: WebSocket;
    try {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/api/ws/jobs/${id}`);
    } catch {
      startPolling(id);
      return;
    }
    wsRef.current = ws;
    ws.onmessage = (ev) => {
      const j = JSON.parse(ev.data) as JobView;
      setJob(j);
      if (isFinished(j.status)) stop();
    };
    ws.onerror = () => startPolling(id);
    ws.onclose = () => {
      if (wsRef.current === ws) startPolling(id);
    };
  }

  useEffect(() => stop, []);

  async function start() {
    setErr(null);
    setJob(null);
    setJobId(null);
    stop();
    setBusy(true);
    try {
      const mode = choice === "mp3" ? "audio" : "video";
      const maxHeight = choice === "best" || choice === "mp3" ? null : Number(choice);
      const id = await createJob(url, mode, maxHeight, headers);
      setJobId(id);
      track(id);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "خطای ناشناخته");
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (jobId) await cancelJob(jobId).catch(() => {});
  }

  const running = jobId !== null && !(job && isFinished(job.status));

  return (
    <div className="border-t p-4 dark:border-gray-800">
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={choice}
          onChange={(e) => setChoice(e.target.value)}
          disabled={running}
          className="rounded-lg border bg-transparent px-3 py-2 dark:border-gray-700"
        >
          <option value="best">بهترین کیفیت (MP4)</option>
          {heights.map((h) => (
            <option key={h} value={h}>
              تا {h}p (MP4)
            </option>
          ))}
          <option value="mp3">فقط صدا (MP3)</option>
        </select>

        <button
          onClick={start}
          disabled={busy || running || result.is_live}
          className="rounded-lg bg-green-600 px-5 py-2 text-white disabled:opacity-50"
        >
          {busy ? "در حال ساخت کار..." : "دانلود"}
        </button>

        {running && (
          <button onClick={cancel} className="rounded-lg border px-4 py-2 dark:border-gray-700">
            لغو
          </button>
        )}
      </div>

      {result.is_live && <p className="mt-3 text-amber-600">دانلود پخش زنده پشتیبانی نمی‌شود.</p>}
      {err && <p className="mt-3 text-red-600">{err}</p>}

      {jobId && (
        <div className="mt-4">
          <div className="mb-1 flex justify-between text-sm">
            <span>{job ? STATUS_FA[job.status] ?? job.status : "در صف"}</span>
            <span dir="ltr">
              {job ? `${Math.round(job.progress ?? 0)}%` : "0%"}
              {job?.speed ? ` · ${(job.speed / 1024 / 1024).toFixed(2)} MB/s` : ""}
              {job?.eta != null && job.status === "downloading" ? ` · ${job.eta}s` : ""}
            </span>
          </div>
          <div className="h-3 overflow-hidden rounded-full bg-gray-200 dark:bg-gray-800">
            <div
              className="h-full bg-blue-600 transition-all"
              style={{ width: `${job?.progress ?? 0}%` }}
            />
          </div>
          {job?.status === "downloading" && (
            <p className="mt-1 text-xs text-gray-500">
              فایل شماره‌ی {job.stream} (برای ویدیو، تصویر و صدا جدا دانلود می‌شوند، پس نوار دو بار پر می‌شود)
            </p>
          )}

          {job?.status === "failed" && (
            <p className="mt-3 rounded-lg bg-red-100 p-3 text-red-800 dark:bg-red-950 dark:text-red-200">
              {job.error}
            </p>
          )}

          {job?.status === "done" && job.download_url && (
            <a
              href={job.download_url}
              className="mt-3 inline-block rounded-lg bg-blue-600 px-5 py-2 text-white"
            >
              دانلود فایل ({formatSize(job.file_size)})
            </a>
          )}
        </div>
      )}
    </div>
  );
}
