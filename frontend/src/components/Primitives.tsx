import { ArrowRight, FolderOpen, LockKeyhole } from "lucide-react";
import type { ReactNode } from "react";
export function SectionHeading({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle: string;
  action?: ReactNode;
}) {
  return (
    <div className="section-heading">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {action}
    </div>
  );
}
export function EmptyState({
  title,
  children,
  action,
  icon,
}: {
  title: string;
  children: ReactNode;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon">
        {icon ?? <FolderOpen size={30} strokeWidth={1.2} />}
      </div>
      <h2>{title}</h2>
      <div className="empty-copy">{children}</div>
      {action}
    </div>
  );
}
export function SetupNote({
  children,
  onSetup,
}: {
  children: ReactNode;
  onSetup?: () => void;
}) {
  return (
    <div className="setup-note">
      <LockKeyhole size={17} />
      <span>{children}</span>
      {onSetup && (
        <button className="text-button" onClick={onSetup}>
          View setup <ArrowRight size={15} />
        </button>
      )}
    </div>
  );
}
export function Tabs({
  items,
  selected,
  onSelect,
  label,
}: {
  items: string[];
  selected: string;
  onSelect: (v: string) => void;
  label: string;
}) {
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {items.map((v) => (
        <button
          key={v}
          role="tab"
          aria-selected={selected === v}
          onClick={() => onSelect(v)}
        >
          {v}
        </button>
      ))}
    </div>
  );
}
