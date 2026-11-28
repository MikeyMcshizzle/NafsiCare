import { queryOptions, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useMemo } from "react";

const DEV_USER = {
  id: "local-dev-user",
  full_name: "Dr. Michael",
  email: "clinician@nafsi.local",
};

export const authQuery = queryOptions({
  queryKey: ["auth", "me"],
  queryFn: async () => {
    const isLoggedOut = localStorage.getItem("nafsi_dev_logged_out") === "true";
    if (isLoggedOut) return { user: null, error: null };
    return { user: DEV_USER, error: null };
  },
  staleTime: Infinity,
  retry: false,
});

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const { data, error, isPending } = useQuery(authQuery);

  const value = useMemo(
    () => ({
      user: data?.user ?? null,
      isAuthenticated: !!data?.user,
      isLoadingAuth: isPending,
      authError:
        data?.error ??
        (error ? { type: "unknown", message: error.message ?? "Failed to load session" } : null),
      refresh: () => queryClient.fetchQuery({ ...authQuery, staleTime: 0 }),
      logout: async () => {
        localStorage.setItem("nafsi_dev_logged_out", "true");
        queryClient.setQueryData(authQuery.queryKey, { user: null, error: null });
        window.location.href = "/login";
      },
      navigateToLogin: () => {
        window.location.href = "/login";
      },
    }),
    [data, error, isPending, queryClient],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>");
  return ctx;
}
