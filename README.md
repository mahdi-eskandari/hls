# HLS / Video Downloader

## اجرا
1. `cp .env.example .env` و مقادیر را عوض کن
2. `docker compose up --build`
3. سایت: http://localhost:8080  — مستندات API: http://localhost:8080/api/docs

## تست بک‌اند
`docker compose exec api pytest -q`

## فازها
- فاز 1: Docker Compose + FastAPI + Redis + Postgres + Next.js  ✅
- فاز 2: /api/extract + صفحه اصلی با کارت پیش‌نمایش  ✅
- فاز 3: Worker، /api/jobs، WebSocket، دانلود فایل ✅

## ارورهای ادیتور در فرانت
یک بار `cd frontend && npm install` بزن و در VS Code دستور `TypeScript: Restart TS Server` را اجرا کن.
