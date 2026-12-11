import { useEffect, useState } from "react";

import { ApiError, api } from "../../api/client";
import {
  AlertIcon,
  BookIcon,
  ChatIcon,
  CheckIcon,
  FileIcon,
  SparkIcon,
  UsersIcon,
} from "../../components/icons";
import { formatBytes } from "../../lib/format";
import type { AdminStats, Health } from "../../types";

export default function AdminOverview({
  onNavigate,
}: {
  onNavigate: (tab: "overview" | "documents" | "users") => void;
}) {
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.get<AdminStats>("/admin/stats"), api.get<Health>("/health")])
      .then(([statsData, healthData]) => {
        setStats(statsData);
        setHealth(healthData);
      })
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Statistikani yuklab bo'lmadi."),
      );
  }, []);

  if (error) return <div className="alert alert--error">{error}</div>;
  if (!stats || !health) {
    return (
      <div className="stat-grid">
        {[0, 1, 2, 3].map((key) => (
          <div className="stat-card stat-card--skeleton" key={key}>
            <span className="skeleton skeleton--line skeleton--short" />
            <span className="skeleton skeleton--line" />
          </div>
        ))}
      </div>
    );
  }

  const cards = [
    {
      label: "Jami hujjatlar",
      value: stats.documents_total,
      hint: `${stats.documents_ready} ta tayyor · ${formatBytes(stats.storage_bytes)}`,
      icon: <BookIcon size={19} />,
      tone: "indigo",
    },
    {
      label: "Xodimlar",
      value: stats.users_total,
      hint: `${stats.users_active} ta faol akkaunt`,
      icon: <UsersIcon size={19} />,
      tone: "teal",
    },
    {
      label: "Indekslangan chunk",
      value: stats.chunks_total,
      hint: "Semantic search uchun bo'laklar",
      icon: <FileIcon size={19} />,
      tone: "amber",
    },
    {
      label: "Suhbatlar",
      value: stats.conversations_total,
      hint: `${stats.messages_total} ta xabar`,
      icon: <ChatIcon size={19} />,
      tone: "rose",
    },
  ];

  return (
    <div className="admin-stack">
      {!health.ai_configured && (
        <div className="alert alert--warning">
          <AlertIcon size={18} />
          <div>
            <strong>OpenAI API kaliti sozlanmagan.</strong>
            <span>
              Hujjatlar indekslanmaydi va chatbot javob bera olmaydi. Loyiha ildizidagi{" "}
              <code>.env</code> faylida <code>OPENAI_API_KEY</code> ni to'ldiring va backendni
              qayta ishga tushiring.
            </span>
          </div>
        </div>
      )}

      <div className="stat-grid">
        {cards.map((card) => (
          <article className="stat-card" key={card.label}>
            <div className={`stat-icon stat-icon--${card.tone}`}>{card.icon}</div>
            <span className="stat-label">{card.label}</span>
            <strong className="stat-value">{card.value.toLocaleString("uz-UZ")}</strong>
            <span className="stat-hint">{card.hint}</span>
          </article>
        ))}
      </div>

      <div className="split-grid">
        <section className="panel">
          <div className="panel-head">
            <h2>Tizim holati</h2>
            <span className="pill pill--live">Jonli</span>
          </div>
          <ul className="status-list">
            <li>
              <span>Ma'lumotlar bazasi</span>
              <span className={`status-chip ${health.database ? "status-chip--ok" : "status-chip--bad"}`}>
                {health.database ? <CheckIcon size={14} /> : <AlertIcon size={14} />}
                {health.database ? "Ulangan" : "Xatolik"}
              </span>
            </li>
            <li>
              <span>AI provayder</span>
              <span className={`status-chip ${health.ai_configured ? "status-chip--ok" : "status-chip--bad"}`}>
                {health.ai_configured ? <CheckIcon size={14} /> : <AlertIcon size={14} />}
                {health.ai_configured ? "Sozlangan" : "Kalit yo'q"}
              </span>
            </li>
            <li>
              <span>Muhit</span>
              <span className="status-value">{health.environment}</span>
            </li>
            <li>
              <span>Versiya</span>
              <span className="status-value">v{health.version}</span>
            </li>
          </ul>
        </section>

        <section className="panel">
          <div className="panel-head">
            <h2>Tezkor amallar</h2>
          </div>
          <div className="quick-actions">
            <button type="button" className="quick-action" onClick={() => onNavigate("documents")}>
              <span className="quick-icon">
                <BookIcon size={18} />
              </span>
              <div>
                <strong>Hujjat yuklash</strong>
                <span>Yangi PDF qo'shish va indekslash</span>
              </div>
              <span className="quick-arrow">→</span>
            </button>
            <button type="button" className="quick-action" onClick={() => onNavigate("users")}>
              <span className="quick-icon">
                <UsersIcon size={18} />
              </span>
              <div>
                <strong>Xodim qo'shish</strong>
                <span>Yangi akkaunt yaratish</span>
              </div>
              <span className="quick-arrow">→</span>
            </button>
          </div>
          <div className="insight">
            <SparkIcon size={17} />
            <p>
              RAG sifati <strong>{stats.documents_ready}</strong> ta tayyor hujjat va{" "}
              <strong>{stats.chunks_total}</strong> ta chunk ustida ishlaydi. Hujjatlar qanchalik
              toza bo'lsa, citation shunchalik aniq bo'ladi.
            </p>
          </div>
        </section>
      </div>

      <section className="panel panel--flat">
        <div className="mini-metrics">
          <div>
            <span>Tayyor</span>
            <strong>{stats.documents_ready}</strong>
          </div>
          <div>
            <span>Jarayonda</span>
            <strong>{stats.documents_processing}</strong>
          </div>
          <div>
            <span>Xatolik</span>
            <strong>{stats.documents_failed}</strong>
          </div>
          <div>
            <span>Saqlangan hajm</span>
            <strong>{formatBytes(stats.storage_bytes)}</strong>
          </div>
        </div>
      </section>
    </div>
  );
}
