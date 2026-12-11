# Arxitektura

## 1. Umumiy ko'rinish

Bilim AI — uch qatlamli monolit: React SPA, FastAPI API va PostgreSQL + pgvector. Alohida
vektor bazasi yoki worker/queue yo'q — bu loyiha hajmi uchun operatsion murakkablikni
kamaytiradi.

```mermaid
flowchart LR
    U[Xodim / Admin] -->|HTTPS| FE[React SPA<br/>Vite]
    FE -->|/api, JWT| API[FastAPI]
    API --> AUTH[Auth + RBAC]
    API --> RAG[RAG orchestrator]
    RAG --> EMB[Embedding API]
    RAG --> LLM[Chat LLM]
    API --> ING[Ingestion<br/>BackgroundTasks]
    ING --> EMB
    API --> DB[(PostgreSQL 16<br/>+ pgvector)]
    ING --> DB
    RAG --> DB
    API --> FS[(PDF storage)]
```

| Komponent | Javobgarlik |
| --- | --- |
| `frontend/` | Login, chat, kutubxona, admin panel; API bilan JWT orqali ishlaydi |
| `app/api/routes/` | HTTP endpointlar, validatsiya, ruxsatlar |
| `app/services/` | PDF, chunking, embedding, LLM, retrieval, RAG, ingestion |
| `app/models/` | SQLAlchemy modellari |
| PostgreSQL | Foydalanuvchilar, hujjatlar, chunklar + vektorlar, suhbatlar |
| Fayl tizimi | Original PDFlar (`backend/storage/uploads`) |

Embedding va chat provayderi **OpenAI-mos API** orqali chaqiriladi: `OPENAI_BASE_URL`
bo'sh bo'lsa OpenAI ishlatiladi, to'ldirilsa Gemini / OpenRouter / Groq / Ollama kabi
boshqa endpoint. Model nomlari va o'lcham `.env` orqali boshqariladi; provayder almashsa
vektorlar mos kelmaydi, shuning uchun hujjatlarni qayta indekslash shart.

---

## 2. Ma'lumot modeli

```mermaid
erDiagram
    USERS ||--o{ CONVERSATIONS : owns
    USERS ||--o{ DOCUMENTS : uploads
    CONVERSATIONS ||--o{ MESSAGES : contains
    DOCUMENTS ||--o{ CHUNKS : "split into"

    USERS {
        uuid id PK
        string email UK
        string full_name
        string hashed_password
        string role "admin | user"
        bool is_active
        datetime last_login_at
    }
    DOCUMENTS {
        uuid id PK
        string title
        string original_filename
        string stored_filename
        string sha256 UK
        bigint size_bytes
        int page_count
        string status "pending|processing|ready|failed"
        int progress
        text error_message
        uuid uploaded_by FK
        datetime created_at
        datetime processed_at
    }
    CHUNKS {
        uuid id PK
        uuid document_id FK
        int page_number
        int chunk_index
        text content
        vector embedding "1536"
    }
    CONVERSATIONS {
        uuid id PK
        uuid user_id FK
        string title
        datetime created_at
        datetime updated_at
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        string role "user|assistant"
        text content
        jsonb sources
        int latency_ms
        datetime created_at
    }
```

Muhim cheklovlar:

- `users.email` — unique; parol faqat bcrypt hash sifatida saqlanadi.
- `documents.sha256` — unique; bir xil fayl ikki marta yuklanmaydi.
- `chunks.document_id` — `ON DELETE CASCADE`; hujjat o'chsa chunklar ham o'chadi.
- `conversations.user_id` — `ON DELETE CASCADE`; akkaunt o'chsa tarix ham o'chadi.
- `messages.sources` — JSONB; javob berilgan paytdagi citation snapshot'i (hujjat keyin
  o'chirilsa ham tarixda ko'rinadi).
- `documents.status` — indekslangan; chat faqat `ready` hujjatlarni qidiradi.

Sxema `init_db()` da avtomatik yaratiladi (`Base.metadata.create_all`) va HNSW indeks
qo'shiladi. Productionda migratsiya uchun Alembic tavsiya etiladi.

---

## 3. Ingestion oqimi

```mermaid
sequenceDiagram
    participant A as Admin
    participant API as FastAPI
    participant BG as BackgroundTask
    participant DB as PostgreSQL
    participant OAI as OpenAI

    A->>API: POST /api/admin/documents (multipart PDF)
    API->>API: kengaytma, content-type, hajm, SHA-256
    API->>DB: Document(status=pending)
    API-->>A: 202 + DocumentOut
    API->>BG: process_document(document_id)

    BG->>DB: status=processing, progress=5
    BG->>BG: pypdf bilan sahifalab matn
    BG->>DB: page_count, progress=10
    BG->>BG: sahifa bo'yicha chunking
    loop har bir batch (64 chunk)
        BG->>OAI: embeddings.create(...)
        OAI-->>BG: 1536-dim vektorlar
        BG->>DB: progress yangilanadi
    end
    BG->>DB: eski chunklarni o'chirish + yangilarini yozish
    BG->>DB: status=ready, progress=100
```

Xatolik yuz bersa `except` bloki `status=failed`, `error_message` (1000 belgigacha) yozadi.
`reprocess` endpoint hujjatni `pending`ga qaytarib, pipeline'ni yana ishga tushiradi.

**Nega BackgroundTasks?** Loyiha bitta instance uchun mo'ljallangan. Uzoq muddatli
productionda Celery/RQ + Redis yoki SQS ishlatish kerak, chunki process restart bo'lsa
jarayondagi vazifalar yo'qoladi. Bu trade-off `docs/EVALUATION.md`da ham qayd etilgan.

---

## 4. Chunking strategiyasi

`app/services/chunking.py`:

1. Har bir sahifa matni alohida tozalanadi (ko'p bo'shliqlar, sarlavha uzilishlari).
2. Chunk o'lchami — `CHUNK_SIZE=900` belgi, overlap `150`.
3. **Chunk hech qachon sahifa chegarasidan oshmaydi.** Bu citation sahifa raqamini aniq
   qilish uchun eng muhim qaror.
4. Har bir chunk `page_number` va shu sahifadagi `chunk_index`ni saqlaydi.
5. Bo'sh sahifalar chunk yaratmaydi.

Trade-off: sahifa chegarasida kontekst uzilishi mumkin, lekin javobdagi sahifa raqami
100% ishonchli bo'ladi. Muqobil — sahifalararo chunk + har bir chunkda sahifa oralig'i;
bu uzunroq kontekst beradi, ammo citation aniqligini murakkablashtiradi.

---

## 5. So'rov (chat) oqimi

```mermaid
sequenceDiagram
    participant U as Xodim
    participant API as FastAPI
    participant DB as PostgreSQL
    participant OAI as OpenAI

    U->>API: POST /api/chat {question, conversation_id?}
    API->>DB: suhbat egaligini tekshirish
    API->>OAI: embed(question)
    OAI-->>API: query vector
    API->>DB: cosine top-6, status=ready, similarity ≥ 0.30
    DB-->>API: chunklar + score
    alt chunklar yo'q
        API-->>U: standart rad javobi (LLM chaqirilmaydi)
    else chunklar bor
        API->>OAI: chat.completions (faqat shu kontekst)
        OAI-->>API: answer + citations JSON
        API->>API: citationlarni validatsiya qilish
        alt citation noto'g'ri / bo'sh
            API-->>U: standart rad javobi
        else citationlar to'g'ri
            API->>DB: Message(user) + Message(assistant, sources)
            API-->>U: javob + manbalar
        end
    end
```

### Grounding siyosati

`app/services/rag.py`:

- `validate_citations`: faqat `1..len(chunks)` oralig'idagi, takrorlanmagan raqamlar.
- `sanitize_answer_markers`: matndagi mavjud bo'lmagan `[n]` belgilarini olib tashlaydi.
- Agar valid citation bo'lmasa — LLM javobi **butunlay tashlanadi** va `REFUSAL_MESSAGE`
  qaytariladi.
- `build_sources`: har bir citation uchun hujjat nomi, fayl nomi, sahifa, 320 belgilik
  parcha va cosine score.

Bu "citation borligi"ni javobning ko'rsatilish sharti qiladi. Model hallucination qilsa ham,
foydalanuvchi grounded bo'lmagan matnni ko'rmaydi.

### Kontekst byudjeti

`MAX_CONTEXT_CHARS=12000`. Har bir chunk raqamlangan blok sifatida beriladi:

```text
[1] Hujjat: Ta'til siyosati | Fayl: tatil_siyosati.pdf | Sahifa: 1
<chunk matni>
```

Birinchi blok har doim qo'shiladi (juda uzun bo'lsa ham), qolganlari byudjetga sig'guncha.
Bu retrieval top-1 muhimligini hisobga oladi.

---

## 6. Frontend arxitekturasi

- `AuthContext` — token (`localStorage`), `user`, `login/logout`, 401 event orqali avtomatik
  chiqish.
- `ProtectedRoute` — token yo'q bo'lsa `/login`; `adminOnly` bo'lsa `user`ni `/chat`ga
  qaytaradi.
- `Layout` — chap sidebar (Yordamchi / Bilimlar bazasi / Admin panel), mobil drawer.
- `ChatPage` — suhbatlar ro'yxati, optimistik savol, markdown javob, manba kartochkalari,
  typing indikator, o'chirish modali.
- `AdminPage` — tablar: Umumiy (statistika + health), Hujjatlar (upload/polling/filter),
  Foydalanuvchilar (CRUD/rol/blok/parol).
- `api/client.ts` — yagona typed fetch wrapper: JWT header, `ApiError`, 401 event, upload va
  PDF download yordamchilari.

Frontend server holatini saqlamaydi; barcha ma'lumot API'dan olinadi. Bu soddalikni
ta'minlaydi, lekin har bir sahifa ochilishida so'rov yuboriladi.

---

## 7. Konfiguratsiya

Barcha sozlamalar `app/core/config.py` (Pydantic Settings) orqali. Manba tartibi:

1. `rag_project/.env`
2. `backend/.env` (agar mavjud bo'lsa)
3. muhit o'zgaruvchilari

Asosiy parametrlar:

| Parametr | Default | Izoh |
| --- | --- | --- |
| `DATABASE_URL` | `...localhost:5434/rag` | asyncpg DSN |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` | javob generatsiyasi |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | 1536 dim |
| `EMBEDDING_DIM` | `1536` | model bilan mos bo'lishi shart |
| `RETRIEVAL_TOP_K` | `6` | kontekstga olinadigan chunk |
| `RETRIEVAL_MIN_SIMILARITY` | `0.30` | cosine chegarasi |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `900` / `150` | chunking |
| `MAX_UPLOAD_MB` | `40` | upload limiti |
| `HISTORY_MESSAGES` | `6` | LLMga beriladigan oldingi xabarlar |

`EMBEDDING_DIM`ni modelga moslamasdan o'zgartirish xatoga olib keladi: embedding servisi
o'lchamni tekshiradi va mos kelmasa `EmbeddingError` qaytaradi.

---

## 8. Asosiy trade-off'lar

| Qaror | Sabab | Narx |
| --- | --- | --- |
| pgvector, alohida vektor DB emas | bitta infra, transactional consistency | masshtablashda alohida indeks servisi kerak bo'lishi mumkin |
| Sahifa bo'yicha chunking | aniq sahifa citation | chegara konteksti uziladi |
| BackgroundTasks | Redis/worker yo'q, oddiy onboarding | restartda vazifa yo'qoladi, gorizontal masshtab cheklangan |
| Qat'iy rad siyosati | hallucinationni foydalanuvchidan yashirish | ba'zan foydali javob ham rad etiladi |
| `create_all` | migratsiyasiz tez start | sxema evolyutsiyasi uchun Alembic kerak |
| Token `localStorage`da | oddiy SPA integratsiya | XSS bo'lsa token o'g'irlanishi mumkin (CSP tavsiya etiladi) |

---

## 9. Kengaytirish yo'nalishlari

1. **Alembic** migratsiyalari va `init_db()`ni faqat dev uchun qoldirish.
2. **Celery/RQ** bilan ingestionni processdan ajratish, retry va dead-letter.
3. **Hybrid search** (BM25 + vektor) va reranker — ayniqsa atamalar/raqamlar uchun.
4. **OCR** (Tesseract yoki cloud) skanerlangan PDFlar uchun.
5. **Streaming javob** (SSE) — birinchi token kechikishini kamaytirish.
6. **Audit log** — kim qaysi hujjatni yukladi/o'chirdi, admin amallari.
7. **Rate limiting** login va chat uchun.
8. **Suhbat xulosasi** uzoq tarix uchun token byudjetini tejash.
