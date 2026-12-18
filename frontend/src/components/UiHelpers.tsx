import { GroupStatus, GroupType, RewardMilestone } from "../api";

export function formatPaise(paise: number): string {
  const rupees = paise / 100;
  return `₹${rupees.toFixed(rupees % 1 === 0 ? 0 : 2)}`;
}

export function formatDateTime(iso?: string | null): string {
  if (!iso) return "—";
  const dt = new Date(iso);
  return dt.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function GroupTypeBadge({ type }: { type: GroupType }) {
  return (
    <span className={`badge ${type === "PERMANENT" ? "badge-blue" : "badge-amber"}`}>
      {type === "PERMANENT" ? "Permanent Group" : "Temporary Meal"}
    </span>
  );
}

export function GroupStatusBadge({ status }: { status: GroupStatus }) {
  if (status === "ACTIVE") {
    return <span className="badge badge-green">Active</span>;
  }
  if (status === "CLOSED") {
    return <span className="badge badge-neutral">Closed</span>;
  }
  return <span className="badge badge-red">Expired</span>;
}

export function DietaryTagBadge({ tag }: { tag: string }) {
  const upper = tag.toUpperCase();
  let cls = "badge-neutral";
  if (upper === "VEG" || upper === "VEGAN" || upper === "GLUTEN_FREE") {
    cls = "badge-green";
  } else if (upper === "NON_VEG") {
    cls = "badge-red";
  } else if (upper.startsWith("CONTAINS_") || upper === "PEANUTS" || upper === "DAIRY") {
    cls = "badge-amber";
  }
  return <span className={`badge ${cls}`}>{upper.replace(/_/g, " ")}</span>;
}

export function RewardStatusBadge({ status }: { status: RewardMilestone["status"] }) {
  if (status === "ACHIEVED") {
    return <span className="badge badge-green">Achieved</span>;
  }
  if (status === "IN_PROGRESS") {
    return <span className="badge badge-amber">In Progress</span>;
  }
  return <span className="badge badge-neutral">Locked</span>;
}

interface ConfirmModalProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmModal({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  danger = false,
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmModalProps) {
  if (!open) return null;
  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-modal-title"
      onClick={() => {
        if (!busy) onCancel();
      }}
    >
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <h3 id="confirm-modal-title" className="card-title" style={{ marginBottom: 8 }}>
          {title}
        </h3>
        <p className="small muted" style={{ marginTop: 0, marginBottom: 18 }}>
          {description}
        </p>
        <div className="row-wrap" style={{ justifyContent: "flex-end" }}>
          <button className="btn" onClick={onCancel} disabled={busy}>
            {cancelLabel}
          </button>
          <button
            className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
            onClick={onConfirm}
            disabled={busy}
          >
            {busy ? "Processing..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
