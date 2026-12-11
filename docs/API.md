# API hujjati

Base URL: `http://localhost:8000/api`  
Interaktiv hujjat: `http://localhost:8000/api/docs` (Swagger), `/api/redoc`.

Autentifikatsiya: `Authorization: Bearer <access_token>`.

Barcha xatolar FastAPI formatida:

```json
{ "detail": "Xabar matni." }
```

---

## 1. Endpointlar jadvali

| Metod | Yo'l | Ruxsat | Tavsif |
| --- | --- | --- | --- |
| `GET` | `/health` | public | DB va AI holati |
| `POST` | `/auth/login` | public | Email/parol → JWT |
| `GET` | `/auth/me` | user | Joriy profil |
| `PUT` | `/auth/me/password` | user | Parolni almashtirish |
| `POST` | `/chat` | user | Savol berish / suhbat davom ettirish |
| `GET` | `/conversations` | user | O'z suhbatlari |
| `GET` | `/conversations/{id}` | owner | Suhbat + xabarlar |
| `DELETE` | `/conversations/{id}` | owner | Suhbatni o'chirish |
| `GET` | `/library/documents` | user | Tayyor hujjatlar ro'yxati |
| `POST` | `/admin/documents` | admin | PDF yuklash |
| `GET` | `/admin/documents` | admin | Hujjatlar (filter/qidiruv) |
| `GET` | `/admin/documents/{id}` | admin | Bitta hujjat |
| `GET` | `/admin/documents/{id}/file` | admin | PDFni yuklab olish |
| `POST` | `/admin/documents/{id}/reprocess` | admin | Qayta indekslash |
| `DELETE` | `/admin/documents/{id}` | admin | Hujjatni o'chirish |
| `GET` | `/admin/stats` | admin | Dashboard statistikasi |
| `GET` | `/admin/users` | admin | Xodimlar ro'yxati |
| `POST` | `/admin/users` | admin | Akkaunt yaratish |
| `PATCH` | `/admin/users/{id}` | admin | Profil/rol/holat/parol |
| `DELETE` | `/admin/users/{id}` | admin | Akkauntni o'chirish |

---

## 2. Tizim

### `GET /health`

```json
{
  "status": "ok",
  "database": true,
  "ai_configured": false,
  "environment": "development",
  "version": "1.0.0"
}
```

`ai_configured=false` bo'lsa chat `503`, upload esa `failed` holat bilan tugaydi.

---

## 3. Auth

### `POST /auth/login`

```json
{ "email": "admin@bilim.uz", "password": "Admin123!" }
```

**200**

```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 43200,
  "user": {
    "id": "5f0c...",
    "email": "admin@bilim.uz",
    "full_name": "Tizim administratori",
    "role": "admin",
    "is_active": true,
    "created_at": "2026-12-11T08:00:00Z",
    "last_login_at": "2026-12-11T09:30:00Z"
  }
}
```

**401** — email yoki parol noto'g'ri. **403** — akkaunt bloklangan.

### `GET /auth/me`

Joriy foydalanuvchi profili (`UserOut`).

### `PUT /auth/me/password`

```json
{ "current_password": "User123!", "new_password": "YangiParol123!" }
```

**204** — yangilandi. **400** — joriy parol noto'g'ri. **422** — yangi parol 8 belgidan qisqa.

---

## 4. Chat

### `POST /chat`

```json
{
  "question": "Yillik ta'til necha ish kuni?",
  "conversation_id": null
}
```

- `question`: 2–4000 belgi.
- `conversation_id`: `null` bo'lsa yangi suhbat yaratiladi; mavjud bo'lsa egalik tekshiriladi.

**200**

```json
{
  "conversation_id": "b0c9...",
  "latency_ms": 1840,
  "message": {
    "id": "9a11...",
    "role": "assistant",
    "content": "Yillik haq to'lanadigan ta'til **24 ish kuni** [1].",
    "sources": [
      {
        "ref": 1,
        "document_id": "3d2f...",
        "document_title": "Ta'til va dam olish siyosati",
        "filename": "tatil_siyosati.pdf",
        "page": 1,
        "snippet": "Xodimga har yili kamida 24 ish kuni ...",
        "score": 0.912
      }
    ],
    "created_at": "2026-12-11T09:31:02Z"
  }
}
```

Maxsus holatlar:

| Holat | Javob |
| --- | --- |
| Retrieval bo'sh yoki citation yo'q | `200`, `content` = standart rad javobi, `sources=[]` |
| OpenAI kaliti yo'q / provayder xatosi | `503` `AI xizmati vaqtincha ishlamayapti...` |
| Begona `conversation_id` | `404` (mavjudligini oshkor qilmaydi) |

Rad javobi (`REFUSAL_MESSAGE`) o'zbek va ingliz tilida, manbasiz javob o'rniga ishlatiladi.

### `GET /conversations`

```json
[
  {
    "id": "b0c9...",
    "title": "Yillik ta'til necha ish kuni?",
    "created_at": "2026-12-11T09:30:00Z",
    "updated_at": "2026-12-11T09:31:02Z"
  }
]
```

Faqat joriy foydalanuvchining suhbatlari, `updated_at` bo'yicha kamayish tartibida.

### `GET /conversations/{id}`

`ConversationOut` + `messages[]` (xronologik). Begona suhbat → `404`.

### `DELETE /conversations/{id}`

**204**. Xabarlar cascade o'chadi. Begona suhbat → `404`.

---

## 5. Kutubxona

### `GET /library/documents`

Faqat `status=ready` hujjatlar:

```json
[
  {
    "id": "3d2f...",
    "title": "Ta'til va dam olish siyosati",
    "original_filename": "tatil_siyosati.pdf",
    "page_count": 2,
    "created_at": "2026-12-11T08:10:00Z"
  }
]
```

---

## 6. Admin — hujjatlar

### `POST /admin/documents`

`multipart/form-data`, maydon nomi `file`.

```bash
curl -X POST http://localhost:8000/api/admin/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@backend/eval/sample_pdfs/tatil_siyosati.pdf"
```

Cheklovlar:

- kengaytma `.pdf`, content-type PDF yoki `application/octet-stream`;
- hajm ≤ `MAX_UPLOAD_MB` (default 40 MB), bo'sh fayl rad etiladi;
- SHA-256 bo'yicha dublikat → `409`.

**202**

```json
{
  "id": "3d2f...",
  "title": "tatil siyosati",
  "original_filename": "tatil_siyosati.pdf",
  "size_bytes": 3072,
  "page_count": 0,
  "status": "pending",
  "progress": 0,
  "error_message": null,
  "uploaded_by": "5f0c...",
  "created_at": "2026-12-11T08:10:00Z",
  "processed_at": null
}
```

Javob qaytishi bilan background task boshlanadi. Holatni `GET /admin/documents` orqali
polling qiling (frontend har 3 sekundda `pending`/`processing` bo'lsa).

### `GET /admin/documents`

Query parametrlar:

| Parametr | Tavsif |
| --- | --- |
| `status` | `pending\|processing\|ready\|failed` |
| `q` | nom yoki fayl nomi bo'yicha `ilike` qidiruv |

Maksimal 500 ta, `created_at` bo'yicha kamayish tartibida.

### `GET /admin/documents/{id}/file`

`application/pdf` javobi, `Content-Disposition: attachment`. Fayl diskda bo'lmasa `404`.

### `POST /admin/documents/{id}/reprocess`

**202** + yangilangan hujjat (`pending`). `processing` paytida `409`.

### `DELETE /admin/documents/{id}`

**204**. DB yozuvi, chunklar va diskdagi PDF o'chadi.

---

## 7. Admin — statistika va xodimlar

### `GET /admin/stats`

```json
{
  "users_total": 2,
  "users_active": 2,
  "documents_total": 4,
  "documents_ready": 4,
  "documents_processing": 0,
  "documents_failed": 0,
  "chunks_total": 37,
  "conversations_total": 3,
  "messages_total": 8,
  "storage_bytes": 11366
}
```

### `GET /admin/users`

`UserOut[]`, `created_at` bo'yicha kamayish tartibida. Ixtiyoriy query parametrlar:
`q` (ism/email bo'yicha qidiruv) va `role` (`admin|user`). Maksimal 500 ta.

### `POST /admin/users`

```json
{
  "full_name": "Aziza Karimova",
  "email": "aziza@kompaniya.uz",
  "password": "Kamida8Belgi!",
  "role": "user"
}
```

**201** + `UserOut`. Email band bo'lsa `409`. Parol < 8 belgi → `422`.

### `PATCH /admin/users/{id}`

Qisman yangilash — istalgan maydon:

```json
{ "role": "admin" }
{ "is_active": false }
{ "full_name": "Yangi Ism" }
{ "password": "YangiParol123!" }
```

Himoyalar:

- o'zini bloklash → `400`;
- o'zini o'chirish → `400`;
- oxirgi faol adminni demote/bloklash/o'chirish → `400`.

### `DELETE /admin/users/{id}`

**204**. Foydalanuvchi va uning suhbatlari cascade o'chadi.

---

## 8. Status kodlari

| Kod | Ma'no |
| --- | --- |
| `200` | Muvaffaqiyat |
| `201` | Yaratildi |
| `202` | Qabul qilindi (background ish) |
| `204` | Muvaffaqiyat, body yo'q |
| `400` | Noto'g'ri amal (masalan, o'zini bloklash) |
| `401` | Token yo'q / muddati tugagan / akkaunt bloklangan |
| `403` | Rol yetarli emas |
| `404` | Resurs topilmadi yoki ruxsat yo'q |
| `409` | Konflikt (dublikat fayl/email, processing) |
| `413` | Fayl juda katta |
| `422` | Validatsiya xatosi |
| `503` | AI provayder mavjud emas |

---

## 9. cURL misollari

```bash
BASE=http://localhost:8000/api

# Login
TOKEN=$(curl -s -X POST $BASE/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@bilim.uz","password":"Admin123!"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

# Hujjat yuklash
curl -X POST $BASE/admin/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@backend/eval/sample_pdfs/tatil_siyosati.pdf"

# Holat
curl -s $BASE/admin/documents -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

# Chat
curl -s -X POST $BASE/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Yillik ta'"'"'til necha ish kuni?"}' | python3 -m json.tool
```
