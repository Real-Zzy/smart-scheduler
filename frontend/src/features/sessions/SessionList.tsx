import { MessageSquare, Plus, Archive, Pencil } from "lucide-react";
import type { Session } from "../../types/api";
import { Button } from "../../components/ui/button";
export function SessionList({
  sessions,
  selected,
  onSelect,
  onCreate,
  onRename,
  onArchive,
  busy,
}: {
  sessions: Session[];
  selected: string | null;
  onSelect: (id: string) => void;
  onCreate: () => void;
  onRename: (s: Session) => void;
  onArchive: (s: Session) => void;
  busy: boolean;
}) {
  return (
    <>
      <div className="sidebar-heading">
        <span>WORKSPACE</span>
        <span className="workspace-dot" />
      </div>
      <Button
        variant="primary"
        className="new-chat"
        onClick={onCreate}
        disabled={busy}
      >
        <Plus size={17} />
        New conversation
      </Button>
      <div className="section-label">
        Conversations <span>{sessions.length}</span>
      </div>
      <nav aria-label="Conversations">
        {sessions.length === 0 && (
          <p className="empty-small">Your conversations will appear here.</p>
        )}
        {sessions.map((s) => (
          <div
            key={s.id}
            className={"session-item " + (selected === s.id ? "selected" : "")}
          >
            <button
              className="session-select"
              aria-current={selected === s.id ? "page" : undefined}
              onClick={() => onSelect(s.id)}
            >
              <MessageSquare size={16} />
              <span>{s.title}</span>
            </button>
            <div className="session-tools">
              <button
                aria-label={`Rename ${s.title}`}
                onClick={() => onRename(s)}
              >
                <Pencil size={13} />
              </button>
              <button
                aria-label={`Archive ${s.title}`}
                onClick={() => onArchive(s)}
              >
                <Archive size={13} />
              </button>
            </div>
          </div>
        ))}
      </nav>
    </>
  );
}
