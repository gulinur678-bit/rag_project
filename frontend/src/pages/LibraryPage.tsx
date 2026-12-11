import { useEffect, useMemo, useState } from "react";

import { ApiError, api } from "../api/client";
import { BookIcon, FileIcon, SearchIcon } from "../components/icons";
import { formatDate } from "../lib/format";
import type { LibraryDocument } from "../types";

export default function LibraryPage() {
  const [documents, setDocuments] = useState<LibraryDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  useEffect(() => {
    api
      .get<LibraryDocument[]>("/documents")
      .then(setDocuments)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Hujjatlarni yuklab bo'lmadi."),
      )
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return documents;
    return documents.filter(
      (document) =>
        document.title.toLowerCase().includes(needle) ||
        document.original_filename.toLowerCase().includes(needle),
    );
  }, [documents, query]);

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <span className="eyebrow">
            <BookIcon size={15} /> Bilimlar bazasi
          </span>
          <h1>Mavjud hujjatlar</h1>
          <p>Yordamchi javob berishda foydalanadigan tasdiqlangan manbalar ro'yxati.</p>
        </div>
        <div className="search-box">
          <SearchIcon size={17} />
          <input
            type="search"
            placeholder="Hujjat qidirish..."
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            aria-label="Hujjat qidirish"
          />
        </div>
      </header>

      {error && <div className="alert alert--error">{error}</div>}

      {loading ? (
        <div className="doc-grid">
          {[0, 1, 2, 3].map((key) => (
            <div className="doc-card doc-card--skeleton" key={key}>
              <span className="skeleton skeleton--icon" />
              <span className="skeleton skeleton--line" />
              <span className="skeleton skeleton--line skeleton--short" />
            </div>
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">
            <BookIcon size={26} />
          </div>
          <h3>Hujjatlar topilmadi</h3>
          <p>
            {documents.length === 0
              ? "Administrator hali hujjat yuklamagan. Hujjatlar tayyor bo'lgach, shu yerda ko'rinadi."
              : "Qidiruv bo'yicha mos hujjat yo'q. Boshqa kalit so'z bilan urinib ko'ring."}
          </p>
        </div>
      ) : (
        <div className="doc-grid">
          {filtered.map((document) => (
            <article className="doc-card" key={document.id}>
              <div className="doc-card-top">
                <div className="file-tile">
                  <FileIcon size={20} />
                </div>
                <span className="pill">{document.page_count} sahifa</span>
              </div>
              <h3>{document.title}</h3>
              <p className="doc-filename">{document.original_filename}</p>
              <div className="doc-card-foot">
                <span className="muted">Qo'shilgan: {formatDate(document.created_at)}</span>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
