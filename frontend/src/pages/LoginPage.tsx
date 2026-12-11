import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { ArrowRightIcon, BookIcon, LockIcon, ShieldIcon, SparkIcon } from "../components/icons";

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return <Navigate to={user.role === "admin" ? "/admin" : "/chat"} replace />;
  }

  const from = (location.state as { from?: string } | null)?.from;

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const loggedIn = await login(email.trim(), password);
      const destination = from && from !== "/login" ? from : loggedIn.role === "admin" ? "/admin" : "/chat";
      navigate(destination, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Kirishda xatolik yuz berdi.");
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemo(kind: "admin" | "user") {
    setEmail(kind === "admin" ? "admin@bilim.uz" : "user@bilim.uz");
    setPassword(kind === "admin" ? "Admin123!" : "User123!");
    setError(null);
  }

  return (
    <div className="login-page">
      <section className="login-hero">
        <div className="login-hero-inner">
          <div className="login-brand">
            <div className="brand-mark brand-mark--light">
              <span>B</span>
            </div>
            <span>Bilim AI</span>
          </div>

          <div className="login-hero-copy">
            <span className="eyebrow eyebrow--light">
              <SparkIcon size={15} /> RAG asosidagi yordamchi
            </span>
            <h1>
              Kompaniya bilimlari
              <br />
              endi bir savol uzoqlikda.
            </h1>
            <p>
              Ichki hujjatlar asosida ishonchli javoblar, har bir javob ostida aniq
              manba va sahifa raqami bilan.
            </p>
          </div>

          <ul className="login-features">
            <li>
              <BookIcon size={18} />
              <div>
                <strong>Barcha hujjatlar, bitta qidiruv</strong>
                <span>PDF siyosatlari, qoidalar va yo'riqnomalar bir joyda.</span>
              </div>
            </li>
            <li>
              <ShieldIcon size={18} />
              <div>
                <strong>Faqat tekshirilgan ma'lumot</strong>
                <span>Ma'lumot topilmasa, tizim taxmin qilmaydi — ochiq aytadi.</span>
              </div>
            </li>
            <li>
              <SparkIcon size={18} />
              <div>
                <strong>Har bir javobda citation</strong>
                <span>Hujjat nomi va sahifa raqami bilan tekshirish oson.</span>
              </div>
            </li>
          </ul>

          <p className="login-footnote">Faqat kompaniya xodimlari uchun · Ichki foydalanish</p>
        </div>
      </section>

      <section className="login-panel">
        <form className="login-card" onSubmit={handleSubmit}>
          <div className="login-card-head">
            <span className="eyebrow">Xush kelibsiz</span>
            <h2>Tizimga kirish</h2>
            <p>Korporativ email va parolingiz bilan davom eting.</p>
          </div>

          {error && <div className="alert alert--error">{error}</div>}

          <label className="field">
            <span>Email</span>
            <input
              type="email"
              autoComplete="username"
              placeholder="ism@kompaniya.uz"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>

          <label className="field">
            <span>Parol</span>
            <input
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>

          <button type="submit" className="btn btn--primary btn--lg" disabled={submitting}>
            {submitting ? <span className="spinner" /> : <LockIcon size={17} />}
            {submitting ? "Tekshirilmoqda..." : "Kirish"}
            {!submitting && <ArrowRightIcon size={17} />}
          </button>

          {import.meta.env.DEV && (
            <div className="demo-box">
              <span>Demo hisoblar</span>
              <div className="demo-actions">
                <button type="button" className="btn btn--ghost btn--sm" onClick={() => fillDemo("admin")}>
                  Administrator
                </button>
                <button type="button" className="btn btn--ghost btn--sm" onClick={() => fillDemo("user")}>
                  Xodim
                </button>
              </div>
            </div>
          )}
        </form>
        <p className="login-footer-note">© {new Date().getFullYear()} Bilim AI · Ichki bilim tizimi</p>
      </section>
    </div>
  );
}
