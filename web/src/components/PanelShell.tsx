import { ReactNode } from "react";
import { usePersistentState } from "../hooks/usePersistentState";

interface PanelShellProps {
  storageKey: string;
  title: string;
  description: string;
  count?: number;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
}

export function PanelShell({
  storageKey,
  title,
  description,
  count,
  children,
  defaultOpen = true,
  className = "",
}: PanelShellProps) {
  const [open, setOpen] = usePersistentState<boolean>(storageKey, defaultOpen);

  return (
    <section className={`panel panel-collapsible ${className}`.trim()}>
      <button className="panel-toggle" onClick={() => setOpen((value) => !value)} type="button">
        <div className="panel-header panel-header-block">
          <div>
            <div className="panel-title-row">
              <h2>{title}</h2>
              {typeof count === "number" ? <span className="count-badge">{count}</span> : null}
            </div>
            <p className="panel-description">{description}</p>
          </div>
          <span className={`panel-chevron ${open ? "open" : ""}`}>⌃</span>
        </div>
      </button>
      <div className={`panel-body ${open ? "open" : "collapsed"}`}>
        <div className="panel-body-inner">{children}</div>
      </div>
    </section>
  );
}
