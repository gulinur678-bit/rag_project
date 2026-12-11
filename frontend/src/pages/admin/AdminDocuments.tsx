import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from "react";

import { ApiError, api, downloadPdf, uploadDocument } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";
import Modal from "../../components/Modal";
import {
  AlertIcon,
  DownloadIcon,
  FileIcon,
  RefreshIcon,
  SearchIcon,
  TrashIcon,
  UploadIcon,
} from "../../components/icons";
import { formatBytes, formatDate } from "../../lib/format";
import type { DocumentStatus, PdfDocument } from "../../types";

const MAX_MB = 40;

export default function AdminDocuments() {
  const [documents, setDocuments] = useState<PdfDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<DocumentStatus | "all">("all");
  const [deleteTarget, setDeleteTarget] = useState<PdfDocument | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const fileInput = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      const rows = await api.get<PdfDocument[]>("/admin/documents");
      setDocuments(rows);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Hujjatlarni yuklab bo'lmadi.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const hasActiveJobs = documents.some(
    (document) => document.status === "pending" || document.status === "processing",
  );

  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = window.setInterval(() => void load(), 3000);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, load]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return documents.filter((document) => {
      const matchesStatus = statusFilter === "all" || document.status === statusFilter;
      const matchesQuery =
        !needle ||
        document.title.toLowerCase().includes(needle) ||
        document.original_filename.toLowerCase().includes(needle);
      return matchesStatus && matchesQuery;
    });
  }, [documents, query, statusFilter]);

  const counts = useMemo(
    () => ({
      ready: documents.filter((document) => document.status === "ready").length,
      processing: documents.filter(
        (document) => document.status === "processing" || document.status === "pending",
      ).length,
      failed: documents.filter((document) => document.status === "failed").length,
    }),
    [documents],
  );

  async function handleFile(file: File | undefined) {
    if (!file) return;
    setError(null);
    setNotice(null);

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Faqat PDF fayllar qabul qilinadi.");
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`Fayl hajmi ${MAX_MB} MB dan oshmasligi kerak.`);
      return;
    }

    setUploading(true);
    try {
      const document = await uploadDocument(file);
      setNotice(`«${document.title}» yuklandi. Indekslash boshlandi.`);
      await load();
      if (fileInput.current) fileInput.current.value = "";
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Faylni yuklab bo'lmadi.");
    } finally {
      setUploading(false);
      setDragging(false);
    }
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    void handleFile(event.dataTransfer.files[0]);
  }

  async function handleReprocess(document: PdfDocument) {
    setBusyId(document.id);
    setError(null);
    try {
      await api.post(`/admin/documents/${document.id}/reprocess`);
      setNotice(`«${document.title}» qayta indekslash navbatiga qo'yildi.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Qayta ishlashni boshlab bo'lmadi.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleDownload(document: PdfDocument) {
    setBusyId(document.id);
    try {
      await downloadPdf(document.id, document.original_filename);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Faylni yuklab bo'lmadi.");
    } finally {
      setBusyId(null);
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.delete(`/admin/documents/${deleteTarget.id}`);
      setNotice(`«${deleteTarget.title}» o'chirildi.`);
      setDeleteTarget(null);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Hujjatni o'chirib bo'lmadi.");
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="admin-stack">
      {error && (
        <div className="alert alert--error">
          <AlertIcon size={18} />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="alert alert--success">
          <span>{notice}</span>
          <button type="button" className="alert-close" onClick={() => setNotice(null)}>
            ×
          </button>
        </div>
      )}

      <div
        className={`upload-zone${dragging ? " upload-zone--active" : ""}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <input
          ref={fileInput}
          type="file"
          accept="application/pdf,.pdf"
          className="sr-only"
          aria-label="PDF fayl tanlash"
          onChange={(event) => void handleFile(event.target.files?.[0])}
        />
        <div className="upload-icon">
          <UploadIcon size={22} />
        </div>
        <div className="upload-copy">
          <strong>{uploading ? "Fayl yuklanmoqda..." : "PDF hujjat yuklang"}</strong>
          <span>Faylni bu yerga tashlang yoki tanlang · maksimum {MAX_MB} MB</span>
        </div>
        <button
          type="button"
          className="btn btn--primary"
          onClick={() => fileInput.current?.click()}
          disabled={uploading}
        >
          {uploading ? <span className="spinner" /> : <UploadIcon size={17} />}
          {uploading ? "Yuklanmoqda" : "Fayl tanlash"}
        </button>
      </div>

      <div className="doc-stats">
        <span className="doc-stat">
          <strong>{documents.length}</strong> jami
        </span>
        <span className="doc-stat doc-stat--ok">
          <strong>{counts.ready}</strong> tayyor
        </span>
        <span className="doc-stat doc-stat--warn">
          <strong>{counts.processing}</strong> jarayonda
        </span>
        <span className="doc-stat doc-stat--bad">
          <strong>{counts.failed}</strong> xatolik
        </span>
      </div>

      <section className="panel">
        <div className="toolbar">
          <div className="search-box search-box--grow">
            <SearchIcon size={17} />
            <input
              type="search"
              placeholder="Hujjat nomi bo'yicha qidirish..."
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
          <select
            className="select"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value as DocumentStatus | "all")}
            aria-label="Holat bo'yicha filter"
          >
            <option value="all">Barcha holatlar</option>
            <option value="ready">Tayyor</option>
            <option value="processing">Ishlanmoqda</option>
            <option value="pending">Navbatda</option>
            <option value="failed">Xatolik</option>
          </select>
          <button type="button" className="icon-btn icon-btn--soft" onClick={() => void load()} title="Yangilash">
            <RefreshIcon />
          </button>
        </div>

        {loading ? (
          <div className="table-loading">
            <span className="spinner spinner--dark" />
            Yuklanmoqda...
          </div>
        ) : documents.length === 0 ? (
          <div className="empty-state empty-state--compact">
            <div className="empty-icon">
              <FileIcon size={24} />
            </div>
            <h3>Hujjatlar yo'q</h3>
            <p>Birinchi PDF hujjatni yuklang — tizim matnni ajratib, qidiruvga tayyorlaydi.</p>
          </div>
        ) : filtered.length === 0 ? (
          <div className="empty-state empty-state--compact">
            <h3>Filtrga mos hujjat topilmadi</h3>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Hujjat</th>
                  <th>Holat</th>
                  <th className="col-compact">Sahifa</th>
                  <th className="col-compact">Hajm</th>
                  <th className="col-secondary">Yuklangan</th>
                  <th className="cell-actions">Amallar</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((document) => (
                  <tr key={document.id}>
                    <td>
                      <div className="doc-cell">
                        <div className="file-tile file-tile--sm">
                          <FileIcon size={17} />
                        </div>
                        <div>
                          <strong>{document.title}</strong>
                          <span>{document.original_filename}</span>
                          {document.status === "failed" && document.error_message && (
                            <span className="doc-error" title={document.error_message}>
                              {document.error_message}
                            </span>
                          )}
                        </div>
                      </div>
                    </td>
                    <td>
                      <StatusBadge status={document.status} />
                      {(document.status === "processing" || document.status === "pending") && (
                        <div className="progress" title={`${document.progress}%`}>
                          <span style={{ width: `${document.progress}%` }} />
                        </div>
                      )}
                    </td>
                    <td className="col-compact">{document.page_count || "—"}</td>
                    <td className="col-compact">{formatBytes(document.size_bytes)}</td>
                    <td className="muted col-secondary">{formatDate(document.created_at)}</td>
                    <td>
                      <div className="row-actions">
                        <button
                          type="button"
                          className="icon-btn icon-btn--soft"
                          title="PDF yuklab olish"
                          disabled={busyId === document.id}
                          onClick={() => void handleDownload(document)}
                        >
                          <DownloadIcon size={16} />
                        </button>
                        <button
                          type="button"
                          className="icon-btn icon-btn--soft"
                          title="Qayta indekslash"
                          disabled={busyId === document.id || document.status === "processing"}
                          onClick={() => void handleReprocess(document)}
                        >
                          <RefreshIcon size={16} />
                        </button>
                        <button
                          type="button"
                          className="icon-btn icon-btn--danger"
                          title="O'chirish"
                          onClick={() => setDeleteTarget(document)}
                        >
                          <TrashIcon size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Modal
        open={Boolean(deleteTarget)}
        title="Hujjatni o'chirish"
        onClose={() => setDeleteTarget(null)}
        footer={
          <>
            <button type="button" className="btn btn--ghost" onClick={() => setDeleteTarget(null)}>
              Bekor qilish
            </button>
            <button type="button" className="btn btn--danger" onClick={confirmDelete} disabled={deleting}>
              {deleting ? <span className="spinner" /> : <TrashIcon size={16} />}
              O'chirish
            </button>
          </>
        }
      >
        <p>
          <strong>«{deleteTarget?.title}»</strong> hujjati, uning barcha chunklari va vektorlari
          o'chiriladi. Chatbot endi bu hujjatdan foydalanmaydi.
        </p>
      </Modal>
    </div>
  );
}
