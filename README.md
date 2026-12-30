<div align="center">

# DocuForge

**Enterprise PDF and Document Processing System**

<p align="center">
  <img src="https://img.shields.io/badge/Flutter-Web-02569B?style=for-the-badge&logo=flutter&logoColor=white" alt="Flutter" />
  <img src="https://img.shields.io/badge/Dart-3.x-0175C2?style=for-the-badge&logo=dart&logoColor=white" alt="Dart" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
</p>

A full-stack document processing and AI resume platform featuring a dark glassmorphic UI and real end-to-end PDF/OCR workflows powered by Flutter Web, FastAPI, and Docker.

</div>

---

## Features

| Tool | Description |
|---|---|
| **AI Resume Builder** | Upload PDF/TXT for AI parsing (Groq), section-by-section editing, AI field improvement, ATS score checker, live preview, and PDF/DOCX export |
| **PDF Merge & Split** | Drag-to-reorder multi-file upload, merge multiple PDFs, or split/extract specific page ranges |
| **Format Converter** | Convert between PDF, Word, Excel, Text, and Image formats with compress & enhance options (automatic **Tesseract OCR fallback** for scanned PDF → Word) |
| **Image ↔ PDF** | Convert images into PDFs with optional OCR text extraction, and convert PDFs to images |
| **Digital Signature** | Draw signatures on a canvas pad and apply them directly onto PDF documents |

---

## Tech Stack

- **Flutter Web + Dart** — Responsive glassmorphic UI with dark theme
- **Riverpod** — State management & async upload/poll task lifecycle
- **GoRouter** — Client-side navigation
- **FastAPI + Uvicorn** — High-performance Python REST backend
- **PyMuPDF & PyPDF2** — PDF parsing, merging, splitting, and rendering
- **Tesseract OCR (`pytesseract`)** — OCR fallback for scanned PDFs & images
- **ReportLab, python-docx & openpyxl** — PDF, Word, and Excel generation
- **Groq API** — Optional LLM integration for resume parsing, improvement & ATS scoring
- **Docker Compose + Nginx** — Containerized single-command full-stack setup

---

## Getting Started

### Option 1: Full App with Docker (Recommended — Real Processing)

```bash
# 1. Create backend env file from template
cp backend/.env.example backend/.env
# (Optional) Add your free Groq API key in backend/.env for the 3 AI buttons

# 2. Build the Flutter Web frontend
cd frontend
flutter pub get
flutter build web --release
cd ..

# 3. Start backend + frontend together
docker compose up --build -d
```

- **Web App:** `http://localhost:8080`
- **Backend API Docs:** `http://localhost:8003/docs`

To stop:
```bash
docker compose down
```

### Option 2: Frontend Only (Dev Mode)

```bash
cd frontend
flutter pub get
flutter run -d chrome
```

> Without the backend running, PDF tools fall back to **mock/demo mode**, while manual Resume Builder and PDF/DOCX export continue to work locally.

---

## Environment Variables

Copy `backend/.env.example` to `backend/.env`:

```env
GROQ_KEY=your_groq_api_key_here
```

- All PDF tools, OCR, Digital Signature, and manual Resume Builder work **without** an API key.
- A free key from [console.groq.com](https://console.groq.com/keys) enables the 3 AI Resume features (`parse-resume`, `improve`, `ats-score`).

---

## Project Structure

```text
DocuForge/
├── backend/
│   ├── main.py                      # FastAPI routes (AI, PDF, OCR, Convert, Sign)
│   ├── requirements.txt             # Python dependencies
│   ├── Dockerfile                   # Python 3.13 + Tesseract OCR image
│   ├── .env.example                 # Environment variable template
│   └── uploads/                     # Runtime file storage (gitignored)
├── frontend/
│   ├── lib/
│   │   ├── main.dart                # App entry point & GoRouter setup
│   │   ├── api_services/
│   │   │   ├── config.dart          # Smart API URL resolution (Docker/dev/prod)
│   │   │   └── ResumeBuilder/
│   │   │       └── services/ai_service.dart
│   │   ├── cards/ResumeBuilder/     # GlassCard, ToolCard, Preview cards
│   │   ├── models/ResumeBuilder/    # TaskStatus, ToolItem
│   │   ├── notifiers/ResumeBuilder/ # TaskNotifier (upload-poll-complete + mock fallback)
│   │   ├── providers/ResumeBuilder/ # Riverpod providers
│   │   ├── routes/ResumeBuilder/    # Route definitions
│   │   ├── screens/ResumeBuilder/   # Dashboard, ResumeBuilder, MergeSplit, Converter, ImageToPdf, Signature
│   │   ├── theme/ResumeBuilder/     # Dark glassmorphic theme
│   │   ├── utils/ResumeBuilder/     # Constants & PDF/DOCX generator
│   │   └── widgets/ResumeBuilder/   # Reusable UI components & web preview helper
│   ├── web/
│   ├── nginx.conf                   # SPA fallback + backend reverse proxy
│   ├── Dockerfile                   # Lightweight Nginx image
│   └── pubspec.yaml
├── docker-compose.yml               # Orchestrates frontend + backend
├── .gitignore
└── README.md
```

---

<div align="center">

**Built with Flutter Web + FastAPI + Docker**

</div>
