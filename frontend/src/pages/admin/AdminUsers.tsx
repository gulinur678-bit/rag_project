import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { ApiError, api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import Modal from "../../components/Modal";
import { AlertIcon, PlusIcon, RefreshIcon, SearchIcon, TrashIcon, UsersIcon } from "../../components/icons";
import { formatDateOnly, initials } from "../../lib/format";
import type { Role, User } from "../../types";

interface CreateForm {
  full_name: string;
  email: string;
  password: string;
  role: Role;
}

const EMPTY_FORM: CreateForm = { full_name: "", email: "", password: "", role: "user" };

export default function AdminUsers() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<Role | "all">("all");
  const [busyId, setBusyId] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState<CreateForm>(EMPTY_FORM);
  const [createError, setCreateError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const [resetTarget, setResetTarget] = useState<User | null>(null);
  const [newPassword, setNewPassword] = useState("");
  const [resetError, setResetError] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<User | null>(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    try {
      const rows = await api.get<User[]>("/admin/users");
      setUsers(rows);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Foydalanuvchilarni yuklab bo'lmadi.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return users.filter((user) => {
      const matchesRole = roleFilter === "all" || user.role === roleFilter;
      const matchesQuery =
        !needle ||
        user.full_name.toLowerCase().includes(needle) ||
        user.email.toLowerCase().includes(needle);
      return matchesRole && matchesQuery;
    });
  }, [users, query, roleFilter]);

  const admins = users.filter((user) => user.role === "admin").length;
  const active = users.filter((user) => user.is_active).length;

  async function updateUser(user: User, payload: Record<string, unknown>, successMessage: string) {
    setBusyId(user.id);
    setError(null);
    try {
      const updated = await api.patch<User>(`/admin/users/${user.id}`, payload);
      setUsers((previous) => previous.map((item) => (item.id === updated.id ? updated : item)));
      setNotice(successMessage);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'zgartirishni saqlab bo'lmadi.");
    } finally {
      setBusyId(null);
    }
  }

  async function createUser(event: FormEvent) {
    event.preventDefault();
    setCreateError(null);
    setCreating(true);
    try {
      const created = await api.post<User>("/admin/users", {
        full_name: createForm.full_name.trim(),
        email: createForm.email.trim(),
        password: createForm.password,
        role: createForm.role,
      });
      setUsers((previous) => [created, ...previous]);
      setNotice(`«${created.full_name}» akkaunti yaratildi.`);
      setCreateOpen(false);
      setCreateForm(EMPTY_FORM);
    } catch (err) {
      setCreateError(err instanceof ApiError ? err.message : "Akkaunt yaratib bo'lmadi.");
    } finally {
      setCreating(false);
    }
  }

  async function resetPassword(event: FormEvent) {
    event.preventDefault();
    if (!resetTarget) return;
    setResetError(null);
    if (newPassword.length < 8) {
      setResetError("Parol kamida 8 belgidan iborat bo'lishi kerak.");
      return;
    }
    setResetting(true);
    try {
      await api.patch<User>(`/admin/users/${resetTarget.id}`, { password: newPassword });
      setNotice(`«${resetTarget.full_name}» uchun parol yangilandi.`);
      setResetTarget(null);
      setNewPassword("");
    } catch (err) {
      setResetError(err instanceof ApiError ? err.message : "Parolni yangilab bo'lmadi.");
    } finally {
      setResetting(false);
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.delete(`/admin/users/${deleteTarget.id}`);
      setUsers((previous) => previous.filter((item) => item.id !== deleteTarget.id));
      setNotice(`«${deleteTarget.full_name}» akkaunti o'chirildi.`);
      setDeleteTarget(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Akkauntni o'chirib bo'lmadi.");
    } finally {
      setDeleting(false);
    }
  }

  const isSelf = (user: User) => user.id === currentUser?.id;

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

      <div className="doc-stats">
        <span className="doc-stat">
          <strong>{users.length}</strong> jami xodim
        </span>
        <span className="doc-stat doc-stat--ok">
          <strong>{active}</strong> faol
        </span>
        <span className="doc-stat">
          <strong>{admins}</strong> administrator
        </span>
      </div>

      <section className="panel">
        <div className="toolbar">
          <div className="search-box search-box--grow">
            <SearchIcon size={17} />
            <input
              type="search"
              placeholder="Ism yoki email bo'yicha qidirish..."
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
          <select
            className="select"
            value={roleFilter}
            onChange={(event) => setRoleFilter(event.target.value as Role | "all")}
            aria-label="Rol bo'yicha filter"
          >
            <option value="all">Barcha rollar</option>
            <option value="admin">Administrator</option>
            <option value="user">Xodim</option>
          </select>
          <button type="button" className="icon-btn icon-btn--soft" onClick={() => void load()} title="Yangilash">
            <RefreshIcon />
          </button>
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => {
              setCreateForm(EMPTY_FORM);
              setCreateError(null);
              setCreateOpen(true);
            }}
          >
            <PlusIcon size={16} />
            Xodim qo'shish
          </button>
        </div>

        {loading ? (
          <div className="table-loading">
            <span className="spinner spinner--dark" />
            Yuklanmoqda...
          </div>
        ) : filtered.length === 0 ? (
          <div className="empty-state empty-state--compact">
            <div className="empty-icon">
              <UsersIcon size={24} />
            </div>
            <h3>Foydalanuvchi topilmadi</h3>
            <p>Qidiruv shartlarini o'zgartiring yoki yangi xodim qo'shing.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Xodim</th>
                  <th>Rol</th>
                  <th>Holat</th>
                  <th className="col-secondary">Oxirgi kirish</th>
                  <th className="cell-actions">Amallar</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((user) => (
                  <tr key={user.id}>
                    <td>
                      <div className="user-cell">
                        <div className="avatar avatar--sm">{initials(user.full_name)}</div>
                        <div>
                          <strong>
                            {user.full_name}
                            {isSelf(user) && <span className="self-tag">Siz</span>}
                          </strong>
                          <span>{user.email}</span>
                        </div>
                      </div>
                    </td>
                    <td>
                      <select
                        className="select select--sm"
                        value={user.role}
                        disabled={isSelf(user) || busyId === user.id}
                        onChange={(event) =>
                          void updateUser(
                            user,
                            { role: event.target.value as Role },
                            `«${user.full_name}» roli o'zgartirildi.`,
                          )
                        }
                      >
                        <option value="user">Xodim</option>
                        <option value="admin">Administrator</option>
                      </select>
                    </td>
                    <td>
                      <button
                        type="button"
                        className={`toggle${user.is_active ? " toggle--on" : ""}`}
                        disabled={isSelf(user) || busyId === user.id}
                        onClick={() =>
                          void updateUser(
                            user,
                            { is_active: !user.is_active },
                            `«${user.full_name}» ${user.is_active ? "bloklandi" : "faollashtirildi"}.`,
                          )
                        }
                        title={
                          isSelf(user)
                            ? "O'zingizni bloklay olmaysiz"
                            : user.is_active
                              ? "Bloklash"
                              : "Faollashtirish"
                        }
                      >
                        <span />
                        {user.is_active ? "Faol" : "Bloklangan"}
                      </button>
                    </td>
                    <td className="muted col-secondary" title={user.last_login_at ?? undefined}>
                      {user.last_login_at ? formatDateOnly(user.last_login_at) : "Hali kirmagan"}
                    </td>
                    <td>
                      <div className="row-actions">
                        <button
                          type="button"
                          className="btn btn--ghost btn--xs"
                          onClick={() => {
                            setResetTarget(user);
                            setNewPassword("");
                            setResetError(null);
                          }}
                        >
                          Parol
                        </button>
                        <button
                          type="button"
                          className="icon-btn icon-btn--danger"
                          title="O'chirish"
                          disabled={isSelf(user)}
                          onClick={() => setDeleteTarget(user)}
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
        open={createOpen}
        title="Yangi xodim qo'shish"
        onClose={() => setCreateOpen(false)}
        footer={
          <>
            <button type="button" className="btn btn--ghost" onClick={() => setCreateOpen(false)}>
              Bekor qilish
            </button>
            <button type="submit" form="create-user-form" className="btn btn--primary" disabled={creating}>
              {creating ? <span className="spinner" /> : <PlusIcon size={16} />}
              Akkaunt yaratish
            </button>
          </>
        }
      >
        <form id="create-user-form" className="form-stack" onSubmit={createUser}>
          {createError && <div className="alert alert--error">{createError}</div>}
          <label className="field">
            <span>To'liq ism</span>
            <input
              value={createForm.full_name}
              onChange={(event) =>
                setCreateForm((previous) => ({ ...previous, full_name: event.target.value }))
              }
              placeholder="Aziza Karimova"
              minLength={2}
              required
            />
          </label>
          <label className="field">
            <span>Email</span>
            <input
              type="email"
              value={createForm.email}
              onChange={(event) =>
                setCreateForm((previous) => ({ ...previous, email: event.target.value }))
              }
              placeholder="aziza@kompaniya.uz"
              required
            />
          </label>
          <label className="field">
            <span>Boshlang'ich parol</span>
            <input
              type="password"
              value={createForm.password}
              onChange={(event) =>
                setCreateForm((previous) => ({ ...previous, password: event.target.value }))
              }
              placeholder="Kamida 8 belgi"
              minLength={8}
              required
            />
          </label>
          <label className="field">
            <span>Rol</span>
            <select
              className="select"
              value={createForm.role}
              onChange={(event) =>
                setCreateForm((previous) => ({ ...previous, role: event.target.value as Role }))
              }
            >
              <option value="user">Xodim</option>
              <option value="admin">Administrator</option>
            </select>
          </label>
        </form>
      </Modal>

      <Modal
        open={Boolean(resetTarget)}
        title="Parolni yangilash"
        onClose={() => setResetTarget(null)}
        footer={
          <>
            <button type="button" className="btn btn--ghost" onClick={() => setResetTarget(null)}>
              Bekor qilish
            </button>
            <button type="submit" form="reset-password-form" className="btn btn--primary" disabled={resetting}>
              {resetting ? <span className="spinner" /> : null}
              Yangilash
            </button>
          </>
        }
      >
        <form id="reset-password-form" className="form-stack" onSubmit={resetPassword}>
          <p>
            <strong>{resetTarget?.full_name}</strong> uchun yangi parol o'rnating. Xodimga parolni
            xavfsiz kanal orqali yetkazing.
          </p>
          {resetError && <div className="alert alert--error">{resetError}</div>}
          <label className="field">
            <span>Yangi parol</span>
            <input
              type="password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              placeholder="Kamida 8 belgi"
              minLength={8}
              required
              autoFocus
            />
          </label>
        </form>
      </Modal>

      <Modal
        open={Boolean(deleteTarget)}
        title="Akkauntni o'chirish"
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
          <strong>{deleteTarget?.full_name}</strong> ({deleteTarget?.email}) akkaunti va uning barcha
          suhbatlari o'chiriladi. Bu amalni qaytarib bo'lmaydi.
        </p>
      </Modal>
    </div>
  );
}
