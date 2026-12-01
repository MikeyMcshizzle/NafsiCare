import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/lib/AuthContext";
import { flagsApi, needsResponse, supervisorApi } from "@/lib/clinicalApi";

const POLL_MS = 10_000;
const FlagsContext = createContext(null);

// One shared check for the clinician's urgent flags. The server does not treat this
// polling as activity, so it cannot keep an unattended session alive.
export function FlagsProvider({ children }) {
  const { user } = useAuth();
  const isSupervisor = user?.role === "supervisor";
  const [flags, setFlags] = useState([]);
  const [escalations, setEscalations] = useState([]);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const running = useRef(false);

  const refresh = useCallback(async () => {
    if (running.current) return;
    running.current = true;
    try {
      // Both lists are fetched together, so a failure in either is shown.
      const [own, escalated] = await Promise.all([
        flagsApi.list(),
        isSupervisor ? supervisorApi.list() : [],
      ]);
      setFlags(own);
      setEscalations(escalated);
      setError("");
    } catch (failure) {
      if (failure?.status === 401) return; // The session guard takes the person to sign-in.
      setError(failure?.message || "Cannot check for urgent flags.");
    } finally {
      running.current = false;
      setLoaded(true);
    }
  }, [isSupervisor]);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, POLL_MS);
    const onVisible = () => document.visibilityState === "visible" && refresh();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [refresh]);

  const waiting = useMemo(() => flags.filter(needsResponse), [flags]);

  const urgent = waiting.length + escalations.length;

  // Make the tab itself show that something is waiting.
  useEffect(() => {
    const base = document.title.replace(/^\(\d+ urgent\) /, "");
    document.title = urgent ? `(${urgent} urgent) ${base}` : base;
    return () => {
      document.title = base;
    };
  }, [urgent]);

  const value = useMemo(
    () => ({ flags, waiting, escalations, error, loaded, refresh }),
    [flags, waiting, escalations, error, loaded, refresh],
  );
  return <FlagsContext.Provider value={value}>{children}</FlagsContext.Provider>;
}

export function useFlags() {
  const value = useContext(FlagsContext);
  if (!value) throw new Error("useFlags needs FlagsProvider");
  return value;
}
