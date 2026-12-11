import { Navigate, useLocation } from "react-router-dom";
import type { ReactNode } from "react";

import { useAuth } from "../auth/AuthContext";

export function FullScreenLoader() {
  return (
    <div className="fullscreen-loader">
      <div className="brand-mark brand-mark--lg">
        <span>B</span>
      </div>
      <span className="spinner spinner--dark" />
    </div>
  );
}

export default function ProtectedRoute({
  children,
  adminOnly = false,
}: {
  children: ReactNode;
  adminOnly?: boolean;
}) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <FullScreenLoader />;
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  if (adminOnly && user.role !== "admin") {
    return <Navigate to="/chat" replace />;
  }
  return <>{children}</>;
}
