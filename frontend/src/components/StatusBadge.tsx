import type { DocumentStatus } from "../types";

const LABELS: Record<DocumentStatus, string> = {
  pending: "Navbatda",
  processing: "Ishlanmoqda",
  ready: "Tayyor",
  failed: "Xatolik",
};

export default function StatusBadge({ status }: { status: DocumentStatus }) {
  return (
    <span className={`badge badge--${status}`}>
      <span className="badge-dot" />
      {LABELS[status]}
    </span>
  );
}
