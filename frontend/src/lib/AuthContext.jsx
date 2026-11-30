import { queryOptions, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useMemo } from "react";
import { authApi } from "@/lib/authApi";

// The backend decides who is signed in. A failed check throws, so access is denied.
export const authQuery = queryOptions({
  queryKey: ["auth", "me"],
  queryFn: authApi.me,
  staleTime: 0,
  retry: false,
  // Always ask, even if the browser thinks it is offline, so a check never silently stalls.
  networkMode: "always",
});

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  // Pages that need the user fetch it through the route gate; public pages do not ask.
  const { data } = useQuery({ ...authQuery, enabled: false });

  const value = useMemo(
    () => ({
      user: data ?? null,
      isAuthenticated: !!data,
      // Throws if the server did not confirm, so we never claim a sign-out that failed.
      logout: async () => {
        await authApi.logout();
        queryClient.clear();
        window.location.assign("/login");
      },
    }),
    [data, queryClient],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>");
  return ctx;
}
