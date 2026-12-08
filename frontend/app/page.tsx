"use client";

import { useState } from "react";
import { extract, formatDuration, formatSize, type ExtractResult, type Headers_ } from "@/lib/api";
import DownloadPanel from "@/components/DownloadPanel";

const HEADER_NAMES = ["Referer", "Origin", "User-Agent", "Cookie"];

export default function Home() {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ExtractResult | null>(null);
  const [headers, setHeaders] = useState<Headers_>({});
  // لینک و هدرهایی که واقعاً بررسی شدند (تغییر بعدی کادرها روی دانلود اثر نگذارد)
  const [source, setSource] = useState<{ url: string; headers: Headers_ }>({ url: "", headers: {} });

  async function onSubmit() {
    setError(null);
    setResult(null);
    if (loading || !url.trim()) return;
    setLoading(true);
    try {
      const used = Object.fromEntries(Object.entries(headers).filter(([, v]) => v.trim()));
      const data = await extract(url.trim(), used);
      setSource({ url: url.trim(), headers: used });
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "خطای ناشناخته");
    } finally {
      setLoading(false);
    }
  }

  async function paste() {
    try {
      setUrl(await navigator.clipboard.readText());
    } catch {
      setError("مرورگر اجازه‌ی خواندن کلیپ‌بورد را نداد؛ لینک را دستی بچسبان.");
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-12">
      <h1 className="mb-2 text-center text-3xl font-bold">دانلودر ویدیو و HLS</h1>
      <p className="mb-8 text-center text-gray-500">
        لینک m3u8، یوتیوب، اینستاگرام یا سایت‌های دیگر را وارد کن
      </p>

      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          dir="ltr"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && onSubmit()}
          placeholder="https://..."
          className="min-w-0 flex-1 rounded-lg border border-gray-300 bg-transparent px-4 py-3 dark:border-gray-700"
        />
        <button onClick={paste} className="rounded-lg border px-3 py-3 dark:border-gray-700">
          چسباندن
        </button>
        <button
          onClick={onSubmit}
          disabled={loading}
          className="rounded-lg bg-blue-600 px-6 py-3 text-white disabled:opacity-50"
        >
          {loading ? "در حال بررسی..." : "دریافت"}
        </button>
      </div>

      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-gray-500">تنظیمات پیشرفته (اگر سایت خطای ۴۰۳ داد)</summary>
        <div className="mt-2 grid gap-2" dir="ltr">
          {HEADER_NAMES.map((name) => (
            <input
              key={name}
              value={headers[name] ?? ""}
              onChange={(e) => setHeaders({ ...headers, [name]: e.target.value })}
              placeholder={name}
              aria-label={name}
              className="rounded-lg border border-gray-300 bg-transparent px-3 py-2 dark:border-gray-700"
            />
          ))}
        </div>
      </details>

      {error && (
        <div className="mt-6 rounded-lg bg-red-100 p-4 text-red-800 dark:bg-red-950 dark:text-red-200">
          {error}
        </div>
      )}

      {result && (
        <section className="mt-8 overflow-hidden rounded-xl border dark:border-gray-800">
          <div className="flex gap-4 p-4">
            {result.thumbnail && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={result.thumbnail}
                alt=""
                referrerPolicy="no-referrer"
                onError={(e) => (e.currentTarget.style.display = "none")}
                className="h-24 w-40 shrink-0 rounded-lg object-cover"
              />
            )}
            <div className="min-w-0">
              <h2 className="break-words font-bold">{result.title}</h2>
              <p className="text-sm text-gray-500">
                {result.uploader ?? "—"} · {result.platform ?? "—"} · مدت: {formatDuration(result.duration)}
                {result.is_live && " · زنده"}
              </p>
            </div>
          </div>
          <DownloadPanel key={result.webpage_url} url={result.webpage_url || source.url} headers={source.headers} result={result} />
          <div className="overflow-x-auto">
          <table className="w-full text-sm" dir="ltr">
            <thead className="bg-gray-100 dark:bg-gray-900">
              <tr>
                <th className="p-2 text-left">ID</th>
                <th className="p-2 text-left">Type</th>
                <th className="p-2 text-left">Resolution</th>
                <th className="p-2 text-left">Ext</th>
                <th className="p-2 text-left">Size</th>
              </tr>
            </thead>
            <tbody>
              {result.formats.map((f, i) => (
                <tr key={`${f.format_id}-${i}`} className="border-t dark:border-gray-800">
                  <td className="p-2">{f.format_id}</td>
                  <td className="p-2">{f.kind}</td>
                  <td className="p-2">{f.resolution ?? (f.height ? `${f.height}p` : "—")}</td>
                  <td className="p-2">{f.ext}</td>
                  <td className="p-2">{formatSize(f.filesize)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </section>
      )}
    </main>
  );
}
