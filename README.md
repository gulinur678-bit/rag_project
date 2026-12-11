# Bilim AI — ichki bilim yordamchisi

Kompaniya ichki hujjatlari (PDF) asosida savollarga **manba va sahifa ko'rsatib** javob beradigan
to'liq ishlaydigan RAG tizimi. Administrator PDF yuklaydi, tizim matnni ajratib, bo'laklarga
(chunk) bo'lib, vektor bazasiga indekslaydi; xodim esa chat orqali savol beradi va har bir javob
ostida iqtiboslar bilan manbalarni ko'radi.

> **Muhim tamoyil:** javob faqat topilgan hujjat bo'laklariga asoslanadi. Retrieval bo'sh bo'lsa
> yoki model haqiqiy manbaga bog'lanmagan javob qaytarsa, tizim o'z javobini **rad etadi** va
> standart "ma'lumot topilmadi" xabarini ko'rsatadi. Grounding qilinmagan matn foydalanuvchiga
> hech qachon chiqmaydi.

## Ekran ko'rinishlari

| Kirish | Chat |
| --- | --- |
| ![Kirish sahifasi](docs/screenshots/login.jpg) | ![Chat va manbalar](docs/screenshots/chat.jpg) |

| Admin — hujjatlar | Admin — xodimlar |
| --- | --- |
| ![Hujjatlar boshqaruvi](docs/screenshots/admin-documents.jpg) | ![Xodimlar boshqaruvi](docs/screenshots/admin-users.jpg) |

---

## Imkoniyatlar

**Xodim paneli**

- JWT orqali kirish, shaxsiy suhbatlar tarixi
- Hujjatlar asosida savol-javob, javobda `[1]`, `[2]` iqtiboslar
- Har bir javob ostida manba: hujjat nomi, fayl nomi, sahifa raqami, moslik foizi, parcha
- Suhbatni yaratish, ochish, o'chirish; markdown javoblar va jadval ro'yxatlari
- "Bilimlar bazasi" — mavjud hujjatlar ro'yxati va qidiruv

**Admin panel**

- Boshqaruv paneli: hujjatlar, xodimlar, chunklar, suhbatlar statistikasi, tizim holati
- PDF yuklash (drag & drop), qayta ishlash jarayonini real vaqtda kuzatish
- Hujjatni yuklab olish, qayta indekslash, o'chirish (chunk va vektorlar bilan birga)
- Xodim akkauntlarini yaratish, rolini o'zgartirish, bloklash/faollashtirish, parolni tiklash
- O'zini bloklash yoki o'chirishdan himoya; oxirgi adminni yo'qotishdan himoya

**RAG va xavfsizlik**

- `pypdf` bilan sahifama-sahifa matn ajratish, sahifa chegarasini buzmaydigan chunking
  (citation aniqligi uchun)
- OpenAI `text-embedding-3-small` (1536 dim) + PostgreSQL `pgvector` (HNSW, cosine)
- `gpt-4o-mini` bilan javob generatsiyasi, qat'iy citation validatsiyasi
- bcrypt parol hashlash, JWT, `admin`/`user` rollari, barcha admin endpointlar himoyalangan
- Fayl hajmi/turi tekshiruvi, SHA-256 orqali dublikatlarni bloklash
- Suhbatlar faqat egasiga ko'rinadi (IDOR himoyasi)

---

## Texnologiyalar

| Qatlam | Texnologiya |
| --- | --- |
| Frontend | React 18, TypeScript, Vite 6, React Router, react-markdown |
| Backend | FastAPI, SQLAlchemy 2 (async), Pydantic v2, Uvicorn |
| Ma'lumotlar bazasi | PostgreSQL 16 + pgvector (Docker) |
| AI | OpenAI `gpt-4o-mini`, `text-embedding-3-small` |
| Auth | JWT (PyJWT), bcrypt |
| Testlar | pytest, pytest-asyncio, httpx |
| Sifat | ruff, `tsc --noEmit`, `vite build` |

---

## Tez boshlash

### 1. Talablar

- Docker Desktop (yoki Docker Engine + Compose)
- Python **3.11+**
- Node.js **20+** va npm
- AI provayder kaliti: **OpenAI** yoki **Google Gemini** (bepul tier) yoki boshqa
  OpenAI-mos API (OpenRouter, Groq, Ollama)

### 2. Konfiguratsiya

```bash
cp .env.example .env
```

`.env` faylida kamida quyidagilarni to'ldiring:

```dotenv
OPENAI_API_KEY=<kalit>
JWT_SECRET=<uzun tasodifiy satr>
```

JWT secret yaratish:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

> `.env` hech qachon gitga qo'shilmaydi (`.gitignore`da). API kalitni kodga yozmang va
> chatga yubormang.

#### AI provayder variantlari

| Provayder | `OPENAI_BASE_URL` | `OPENAI_CHAT_MODEL` | `OPENAI_EMBEDDING_MODEL` |
| --- | --- | --- | --- |
| OpenAI | bo'sh | `gpt-4o-mini` | `text-embedding-3-small` |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` | `gemini-embedding-2` |
| OpenRouter | `https://openrouter.ai/api/v1` | provayderdagi model ID | — (embedding yo'q, Gemini/Ollama ishlating) |

Gemini kaliti: <https://aistudio.google.com/apikey>. Provayder almashganda embedding
vektorlari ham o'zgaradi — barcha hujjatlarni **qayta indekslash** shart.

Sozlamani tekshirish (kalit chop etilmaydi):

```bash
cd backend
.venv/bin/python scripts/check_ai.py
```

Skript embedding o'lchami va chat javobini tekshiradi. Agar provayder `dimensions`
parametrini qo'llamasa, `.env`da `EMBEDDING_SEND_DIMENSIONS=false` qiling va
`EMBEDDING_DIM`ni real o'lchamga moslang.

### 3. Ma'lumotlar bazasi

```bash
make db-up          # yoki: docker compose up -d db
```

PostgreSQL hostda **5434** portga bog'lanadi (5433 band bo'lgan lokal Postgres bilan
to'qnashmasligi uchun). Ulanish satri:

```dotenv
DATABASE_URL=postgresql+asyncpg://rag:rag@localhost:5434/rag
```

### 4. Backend

```bash
make backend-install     # venv + pip install
make backend             # http://localhost:8000
```

Jadval va `pgvector` kengaytmasi birinchi ishga tushishda avtomatik yaratiladi, demo
foydalanuvchilar seed qilinadi. Swagger: <http://localhost:8000/api/docs>, health:
<http://localhost:8000/api/health>.

### 5. Frontend

Yangi terminalda:

```bash
make frontend-install
make frontend            # http://localhost:5173
```

Vite `/api` so'rovlarini `localhost:8000` ga proxy qiladi.

### 6. Demo akkauntlar

| Rol | Email | Parol |
| --- | --- | --- |
| Administrator | `admin@bilim.uz` | `Admin123!` |
| Xodim | `user@bilim.uz` | `User123!` |

> Demo akkauntlar faqat development uchun. Productionda `SEED_DEMO_USERS=false` qiling va
> parollarni almashtiring.

### 7. Hujjatlarni indekslash

1. `make seed-pdfs` — `backend/eval/sample_pdfs` ichida 4 ta o'zbekcha namuna PDF yaratadi.
2. Admin sifatida kiring → **Hujjatlar** → PDF(lar)ni yuklang.
3. Holat `pending → processing → ready` bo'lguncha kuzatiladi (progress bar).
4. **Yordamchi** bo'limida savol bering.

> Agar `OPENAI_API_KEY` bo'lmasa, yuklash `failed` holatida tugaydi va chat `503` qaytaradi —
> bu kutilgan holat. Kalit qo'shib, backendni qayta ishga tushiring va hujjatni
> **qayta indekslang**.

---

## Buyruqlar

```bash
make help               # barcha buyruqlar
make db-up / db-down    # PostgreSQL
make backend            # FastAPI (8000)
make frontend           # Vite (5173)
make test               # backend testlari (28 ta)
make seed-pdfs          # namuna PDFlar
make eval               # retrieval evaluatsiyasi
```

Qo'lda:

```bash
cd backend && .venv/bin/pytest -q
cd frontend && npm run build
cd backend && .venv/bin/python scripts/evaluate_retrieval.py --answers
cd backend && .venv/bin/python scripts/check_ai.py
```

---

## Loyiha tuzilishi

```text
rag_project/
├── backend/
│   ├── app/
│   │   ├── api/routes/     # auth, chat, library, admin, admin_documents
│   │   ├── core/           # config, database, security, deps
│   │   ├── models/         # User, Document, Chunk, Conversation, Message
│   │   ├── schemas/        # Pydantic sxemalar
│   │   └── services/       # pdf, chunking, embeddings, llm, retrieval, rag, ingestion
│   ├── eval/               # dataset.json + namuna PDFlar
│   ├── scripts/            # PDF generator, retrieval evaluatsiyasi
│   ├── tests/              # unit + integratson testlar
│   └── storage/uploads/    # yuklangan PDFlar (gitignored)
├── frontend/
│   └── src/
│       ├── api/            # typed fetch client
│       ├── auth/           # AuthContext
│       ├── components/     # Layout, Modal, ProtectedRoute, StatusBadge, icons
│       └── pages/          # Login, Chat, Library, Admin (+ admin/*)
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API.md
│   ├── EVALUATION.md
│   └── SECURITY.md
├── docker-compose.yml
├── Makefile
└── .env.example
```

---

## RAG oqimi qisqacha

```text
PDF → sahifalab matn → chunk (900 belgi, 150 overlap, sahifa chegarasidan oshmaydi)
    → embedding (1536) → pgvector (HNSW cosine)

Savol → embedding → top-6 chunk (cosine ≥ 0.30)
      → LLM (faqat shu chunklar kontekstida) → JSON: answer + citations
      → citationlar tekshiriladi → manbalar quriladi → javob saqlanadi
      → agar manba yo'q / citation noto'g'ri → standart rad javobi
```

Batafsil: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Testlar va sifat

```bash
cd backend && .venv/bin/pytest -q
# 28 passed
```

Qamrov: parol hash va JWT, rolga asoslangan ruxsatlar, chat maxfiyligi, upload validatsiyasi,
pgvector qidiruvi, ingestion pipeline (mock embedding), chunking, citation validatsiyasi,
grounding/rad javobi.

Retrieval sifati `backend/eval/dataset.json` (9 javobli + 1 rad etilishi kerak savol) asosida
o'lchanadi — [docs/EVALUATION.md](docs/EVALUATION.md).

---

## Hujjatlar

- [Arxitektura](docs/ARCHITECTURE.md) — komponentlar, ma'lumot modeli, oqimlar, trade-off'lar
- [API](docs/API.md) — endpointlar, misollar, xatolar
- [Evaluatsiya](docs/EVALUATION.md) — dataset, metrikalar, natijalarni talqin qilish
- [Xavfsizlik](docs/SECURITY.md) — threat model, himoyalar, production checklist

---

## Muammolarni bartaraf etish

| Muammo | Yechim |
| --- | --- |
| `AI kaliti sozlanmagan` | `.env`da `OPENAI_API_KEY`ni to'ldiring, backendni qayta ishga tushiring |
| AI javob bermayapti / 503 | `.venv/bin/python scripts/check_ai.py` bilan provayder, model va limitlarni tekshiring |
| Hujjat `failed`, "matn ajratib olinmadi" | PDF skanerlangan rasm bo'lishi mumkin; OCR qo'llab-quvvatlanmaydi |
| `port 5434 already allocated` | `docker compose down`, band portni bo'shating yoki compose'da portni o'zgartiring |
| Backend DBga ulanmayapti | `make db-up` va `docker compose ps` holatini tekshiring |
| Frontend 401 | Token muddati tugagan; qayta kiring |
| `npm run build` xatosi | `node -v` ≥ 20, `rm -rf node_modules && npm install` |

---

## Litsenziya

O'quv loyihasi (Junior AI Engineer topshirig'i). Ichki foydalanish uchun.
