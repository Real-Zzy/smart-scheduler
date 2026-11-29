import { useEffect, useState } from "react";

/** Wake at the server deadline even when query data remains structurally unchanged. */
export function useDeadline(deadline?: string | null) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const end = deadline ? Date.parse(deadline) : NaN;
    if (!Number.isFinite(end) || end <= Date.now()) return;
    const delay = Math.max(0, Math.min(end - Date.now() + 1, 2147483647));
    const timer = window.setTimeout(() => setNow(Date.now()), delay);
    return () => window.clearTimeout(timer);
  }, [deadline, now]);
  return !!deadline && Date.parse(deadline) <= Math.max(now, Date.now());
}
