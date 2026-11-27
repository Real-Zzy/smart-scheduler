import { useState } from "react";
import { ArrowUp } from "lucide-react";
import { Button } from "../../components/ui/button";
export function Composer({
  busy,
  onSend,
}: {
  busy: boolean;
  onSend: (text: string) => Promise<boolean>;
}) {
  const [draft, setDraft] = useState("");
  async function send() {
    if (busy || !draft.trim()) return;
    const text = draft;
    if (await onSend(text))
      setDraft((current) => (current === text ? "" : current));
  }
  return (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        void send();
      }}
    >
      <textarea
        aria-label="Message CalPilot"
        disabled={busy}
        placeholder="Ask about your schedule, or plan a meeting…"
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        rows={2}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            void send();
          }
        }}
      />
      <div className="composer-footer">
        <span>Review every change before it happens.</span>
        <Button
          type="submit"
          variant="primary"
          disabled={busy || !draft.trim()}
          aria-label="Send message"
        >
          <ArrowUp size={17} />
        </Button>
      </div>
    </form>
  );
}
