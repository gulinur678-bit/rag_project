import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { initials } from "../lib/format";
import {
  BookIcon,
  ChatIcon,
  LogoutIcon,
  MenuIcon,
  ShieldIcon,
  CloseIcon,
} from "./icons";

export default function Layout() {
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);

  if (!user) return null;

  const nav = (
    <>
      <nav className="sidebar-nav">
        <NavLink
          to="/chat"
          className={({ isActive }) => `nav-link${isActive ? " nav-link--active" : ""}`}
          onClick={() => setMenuOpen(false)}
        >
          <ChatIcon size={19} />
          <span>Yordamchi</span>
        </NavLink>
        <NavLink
          to="/library"
          className={({ isActive }) => `nav-link${isActive ? " nav-link--active" : ""}`}
          onClick={() => setMenuOpen(false)}
        >
          <BookIcon size={19} />
          <span>Bilimlar bazasi</span>
        </NavLink>
        {user.role === "admin" && (
          <NavLink
            to="/admin"
            className={({ isActive }) => `nav-link${isActive ? " nav-link--active" : ""}`}
            onClick={() => setMenuOpen(false)}
          >
            <ShieldIcon size={19} />
            <span>Admin panel</span>
          </NavLink>
        )}
      </nav>

      <div className="sidebar-footer">
        <div className="user-card">
          <div className="avatar">{initials(user.full_name)}</div>
          <div className="user-card-info">
            <strong>{user.full_name}</strong>
            <span>{user.role === "admin" ? "Administrator" : "Xodim"}</span>
          </div>
        </div>
        <button type="button" className="logout-btn" onClick={logout}>
          <LogoutIcon size={17} />
          Chiqish
        </button>
      </div>
    </>
  );

  return (
    <div className="app-shell">
      <aside className={`sidebar${menuOpen ? " sidebar--open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-mark">
            <span>B</span>
          </div>
          <div>
            <strong>Bilim AI</strong>
            <small>Ichki bilim yordamchisi</small>
          </div>
          <button
            type="button"
            className="icon-btn sidebar-close"
            onClick={() => setMenuOpen(false)}
            aria-label="Menyuni yopish"
          >
            <CloseIcon />
          </button>
        </div>
        {nav}
      </aside>

      {menuOpen && <div className="sidebar-overlay" onClick={() => setMenuOpen(false)} />}

      <div className="app-body">
        <header className="mobile-bar">
          <button
            type="button"
            className="icon-btn"
            onClick={() => setMenuOpen(true)}
            aria-label="Menyuni ochish"
          >
            <MenuIcon />
          </button>
          <div className="mobile-brand">
            <div className="brand-mark brand-mark--sm">
              <span>B</span>
            </div>
            Bilim AI
          </div>
        </header>
        <main className="app-main">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
