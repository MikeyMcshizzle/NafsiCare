import { createContext, useContext, useMemo, useState } from "react";

const WorkspaceChromeContext = createContext({ compact: false, setCompact: () => {} });

export function WorkspaceChromeProvider({ children }) {
  const [compact, setCompact] = useState(false);
  const value = useMemo(() => ({ compact, setCompact }), [compact]);
  return (
    <WorkspaceChromeContext.Provider value={value}>{children}</WorkspaceChromeContext.Provider>
  );
}

/** Reads the workspace chrome state so a screen can shrink the left rail. */
export function useWorkspaceChrome() {
  return useContext(WorkspaceChromeContext);
}