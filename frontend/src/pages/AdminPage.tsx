import { useState } from "react";

import { BookIcon, ShieldIcon, UsersIcon } from "../components/icons";
import AdminDocuments from "./admin/AdminDocuments";
import AdminOverview from "./admin/AdminOverview";
import AdminUsers from "./admin/AdminUsers";

type Tab = "overview" | "documents" | "users";

const TABS: { id: Tab; label: string }[] = [
  { id: "overview", label: "Umumiy" },
  { id: "documents", label: "Hujjatlar" },
  { id: "users", label: "Foydalanuvchilar" },
];

export default function AdminPage() {
  const [tab, setTab] = useState<Tab>("overview");

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <span className="eyebrow">
            <ShieldIcon size={15} /> Administratsiya
          </span>
          <h1>Boshqaruv paneli</h1>
          <p>Hujjatlar bazasi, qayta ishlash holati va xodimlar akkauntlarini boshqaring.</p>
        </div>
        <div className="admin-tabs" role="tablist" aria-label="Admin bo'limlari">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={tab === item.id}
              className={`admin-tab${tab === item.id ? " admin-tab--active" : ""}`}
              onClick={() => setTab(item.id)}
            >
              {item.id === "documents" && <BookIcon size={16} />}
              {item.id === "users" && <UsersIcon size={16} />}
              {item.label}
            </button>
          ))}
        </div>
      </header>

      {tab === "overview" && <AdminOverview onNavigate={setTab} />}
      {tab === "documents" && <AdminDocuments />}
      {tab === "users" && <AdminUsers />}
    </div>
  );
}
