import { redirect } from "@tanstack/react-router";
import { authQuery } from "@/lib/AuthContext";

/**
 * The login gate for the pathless `_authed` layout. It asks the backend on every
 * navigation. If the check itself fails, it throws and the error screen shows instead
 * of the page. This only guards screens: each backend endpoint must check for itself.
 */
export async function requireSignedIn({ context, location }) {
  const user = await context.queryClient.fetchQuery(authQuery);
  if (user) return { user };
  throw redirect({ to: "/login", search: { returnTo: location.href } });
}
