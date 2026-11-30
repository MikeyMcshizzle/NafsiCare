import { createFileRoute } from "@tanstack/react-router";
import { requireSignedIn } from "@/components/auth/AuthGate";
import SessionGuard from "@/components/auth/SessionGuard";
import AppShell from "@/components/AppShell";

export const Route = createFileRoute("/_authed")({
  ssr: false,
  beforeLoad: requireSignedIn,
  component: Workspace,
});

function Workspace() {
  const { user } = Route.useRouteContext();
  return (
    <SessionGuard userId={user.id}>
      <AppShell />
    </SessionGuard>
  );
}