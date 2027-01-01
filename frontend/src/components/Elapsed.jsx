import { useEffect, useState } from "react";
import { formatDuration } from "../lib/format.js";

export default function Elapsed({ since }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const start = typeof since === "number" ? since : new Date(since).getTime();
  return <span className="elapsed">{formatDuration((now - start) / 1000)}</span>;
}
