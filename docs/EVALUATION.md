# Evaluatsiya

Loyihada ikki daraja tekshiruv bor:

1. **Avtomatik testlar** (`pytest`) — kod, xavfsizlik, chunking, citation mantiq, API.
2. **Retrieval/answer evaluatsiyasi** (`scripts/evaluate_retrieval.py`) — haqiqiy hujjatlar va
   OpenAI ustida sifat ko'rsatkichlari.

---

## 1. Test to'plami

```bash
cd backend
.venv/bin/pytest -q
```

Kutilgan natija: **28 passed**.

| Fayl | Nima tekshiriladi |
| --- | --- |
| `test_security.py` | bcrypt roundtrip, buzilgan hash, JWT subject/role, muddati o'tgan va o'zgartirilgan token |
| `test_api_integration.py` | login, admin/user ruxsatlari, o'zini bloklash/o'chirish taqiqi, chat tarixi va maxfiyligi, upload validatsiyasi, dublikat |
| `test_chunking.py` | matn tozalash, chunk o'lchami/overlap, sahifalararo o'tmaslik, bo'sh sahifa |
| `test_citations.py` | noto'g'ri/takroriy citationlarni tashlash, markerlarni tozalash, `build_sources` |
| `test_llm_context.py` | kontekst bloklarining raqamlanishi va belgi byudjeti |
| `test_rag_guard.py` | retrieval bo'sh → LLM chaqirilmaydi; citationsiz javob → rad; grounded javob → manbalar |
| `test_retrieval_integration.py` | pgvector tartiblash/status filter, ingestion pipeline (mock embedding) |

Testlar `rag_test` bazasini avtomatik yaratadi va jadvallarni tozalaydi. Docker DB ishlamasa,
integration testlar skip bo'ladi.

---

## 2. Retrieval dataset

`backend/eval/dataset.json` — 10 ta savol: 9 ta javobli, 1 ta ataylab javobsiz.

| ID | Savol | Kutilgan hujjat | Kalit so'zlar |
| --- | --- | --- | --- |
| `work-hours` | Kompaniyada ish vaqti qanday? | `ichki_tartib_qoidalari.pdf` | 09:00, 18:00 |
| `lunch-break` | Tushlik tanaffusi qachon va qancha? | `ichki_tartib_qoidalari.pdf` | 13:00, 14:00 |
| `remote-days` | Haftada necha kun masofadan ishlash mumkin? | `ichki_tartib_qoidalari.pdf` | 2 kun |
| `vacation-days` | Yillik ta'til necha ish kuni? | `tatil_siyosati.pdf` | 24 ish kuni |
| `vacation-request` | Ariza qancha oldin topshiriladi? | `tatil_siyosati.pdf` | 14 kalendar kun |
| `password-policy` | Parol uzunligi va almashtirish muddati? | `malumotlar_xavfsizligi.pdf` | 12 belgi, 90 kunda |
| `vpn-rule` | Umumiy Wi-Fi'da qanday qoida? | `malumotlar_xavfsizligi.pdf` | VPN |
| `hotel-limit` | Toshkentda mehmonxona limiti? | `xarajatlarni_qoplash.pdf` | 700 000 |
| `expense-deadline` | Xarajat hisoboti necha kunda topshiriladi? | `xarajatlarni_qoplash.pdf` | 5 ish kuni |
| `unanswerable` | Avtomobil parkida nechta mashina bor? | — | rad etilishi shart |

Dataset ataylab ikki turdagi qiyin holatni qamraydi:

- **raqamli faktlar** (`24 ish kuni`, `90 kunda`, `700 000`) — embeddinglar raqamlarni zaif
  farqlaydi, shuning uchun keyword tekshiruvi ham qo'shilgan;
- **javobsiz savol** — tizim mavjud bo'lmagan ma'lumotni o'ylab topmasligi kerak.

---

## 3. Ishga tushirish

### 3.1. Tayyorlash

```bash
make db-up
make seed-pdfs
make backend
```

Admin panel orqali `backend/eval/sample_pdfs` ichidagi 4 ta PDFni yuklang va hammasi
`ready` bo'lishini kuting. `.env`da `OPENAI_API_KEY` bo'lishi shart.

### 3.2. Faqat retrieval

```bash
cd backend
.venv/bin/python scripts/evaluate_retrieval.py
```

Har bir savol uchun embedding hisoblanadi va pgvector'dan top-6 chunk olinadi. LLM
chaqirilmaydi — tez va arzon.

### 3.3. To'liq RAG (citation + grounding)

```bash
.venv/bin/python scripts/evaluate_retrieval.py --answers
```

Qo'shimcha ravishda `answer_question()` ishlaydi: LLM javobi, citationlar, rad holati
tekshiriladi. Bu OpenAI token sarflaydi.

### 3.4. CI uchun qat'iy rejim

```bash
.venv/bin/python scripts/evaluate_retrieval.py --answers --strict
```

Property ballari maqsadga yetmasa yoki hallucination aniqlansa, exit code `1`.

---

## 4. Metrikalar

### Retrieval

| Metrika | Formula | Maqsad |
| --- | --- | --- |
| **Hit@k** | kutilgan hujjat top-k ichida bo'lgan savollar / javobli savollar | ≥ 90% |
| **MRR** | `mean(1 / birinchi topilgan rank)` | ≥ 0.80 |
| **Keyword recall** | topilgan kutilgan kalit so'zlar / barcha kalit so'zlar (top-k matn bo'yicha) | ≥ 80% |

`must_refuse` savol uchun "hit" — hech qanday hujjat topilmasligi yoki kutilgan hujjat
bo'lmasligi.

### Javob sifati (`--answers`)

| Metrika | Ma'nosi |
| --- | --- |
| **Answer keyword recall** | javobda kutilgan faktlar ulushi |
| **Citation precision** | manbalar ichida kutilgan hujjat ulushi |
| **Valid citations** | javobdagi barcha `[n]` haqiqiy manbalarga mos kelishi |
| **Refusal correct** | javobsiz savolda tizim rad etgani |
| **Potential hallucinations** | javob berilgan, lekin citation noto'g'ri yoki manba boshqa hujjatdan |

Skript `FAIL` belgisi bilan muammoli savollarni ko'rsatadi va yakunda `Passed: N/M`.

---

## 5. Natijalarni talqin qilish

- **Hit@6 past, keyword recall yuqori** — chunk topilgan, lekin noto'g'ri hujjatdan. Chunking
  yoki embedding sifatini tekshiring.
- **Hit@6 yuqori, answer keyword past** — retrieval yaxshi, LLM faktni tashlab ketgan yoki
  kontekst byudjeti qisqartirgan. `MAX_CONTEXT_CHARS` va promptni ko'ring.
- **Citation precision past** — model bir nechta hujjatni aralashtiryapti; `top_k`ni
  kamaytirish yoki reranker qo'shish mumkin.
- **`unanswerable` FAIL** — model javob berishga urinayapti. `RETRIEVAL_MIN_SIMILARITY`ni
  oshirish yoki promptdagi rad qoidasini kuchaytirish kerak.
- **Barcha savollar `503`** — `OPENAI_API_KEY` yo'q yoki noto'g'ri.

> **Joriy holat:** ushbu muhitda OpenAI kaliti mavjud emas, shuning uchun real raqamlar hali
> olinmagan. Skript kalitsiz ham ishlaydi va har bir savol uchun aniq xato matnini ko'rsatadi.
> Kalit qo'shilgach, yuqoridagi buyruq bilan natijalarni yozib oling.

---

## 6. Qo'lda QA checklist

Avtomatik testlar bilan qoplanmagan UI/UX va grounding holatlari:

**Auth va ruxsat**

- [ ] `user@bilim.uz` bilan `/admin`ga kirish → `/chat`ga qaytaradi.
- [ ] Token yo'q holda `/chat` → `/login`.
- [ ] Admin o'zini bloklay olmaydi (tugma disabled + API `400`).
- [ ] Oxirgi adminni o'chirish → `400`.

**Hujjat hayotiy sikli**

- [ ] PDF yuklash → `pending → processing → ready`, progress ko'rinadi.
- [ ] Bir xil PDFni qayta yuklash → `409` xabari.
- [ ] PDF bo'lmagan fayl → xato.
- [ ] `reprocess` → eski chunklar takrorlanmaydi.
- [ ] O'chirish → kutubxonadan va chat manbalaridan yo'qoladi.

**Chat**

- [ ] Javobda `[1]` va manba kartochkasi: hujjat nomi + sahifa.
- [ ] Javobsiz savol → standart rad javobi, manbalar bo'sh.
- [ ] Suhbatni yangilash → tarix saqlangan.
- [ ] Boshqa foydalanuvchi suhbatini ID orqali ochish → `404`.
- [ ] Mobil ko'rinishda sidebar va chat ishlaydi.

**Grounding**

- [ ] LLM citation qaytarmasa, foydalanuvchi matni ko'rinmaydi (rad javobi).
- [ ] Javobdagi `[n]` faqat ko'rsatilgan manbalarga mos.
- [ ] Manba parchasida sahifa raqami to'g'ri.

---

## 7. Cheklovlar

1. **Skanerlangan PDF** — OCR yo'q; matn ajratilmasa hujjat `failed`.
2. **Jadval/rasm ichidagi matn** — `pypdf` faqat matn qatlamini oladi.
3. **Raqamli faktlar** — embeddinglar `700 000` va `700 100`ni yaxshi ajratmaydi; hybrid
   search kelajakda yaxshilaydi.
4. **Ko'p tillilik** — dataset o'zbekcha; boshqa tillarda sifat alohida o'lchanmagan.
5. **Kichik namuna** — 10 savol statistik jihatdan kichik; productionda 50–100 savollik
   dataset tavsiya etiladi.
6. **Bir instance** — BackgroundTasks restartda yo'qoladi; evaluation paytida backendni
   qayta ishga tushirmang.

---

## 8. Kelajakdagi yaxshilanishlar

- Reranker (masalan, `bge-reranker`) bilan top-20 → top-6.
- Hybrid BM25 + vektor, ayniqsa raqamlar va atamalar uchun.
- LLM-as-judge bilan javob to'liqligi va sodiqligini baholash.
- Regression uchun natijalarni JSON sifatida saqlash va CI'da solishtirish.
- Foydalanuvchi feedback (`👍/👎`) va past baholi javoblarni alohida datasetga yig'ish.
