import { GroupStatus, GroupType } from "../api";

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
