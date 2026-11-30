import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { authApi } from "@/lib/authApi";

const CHECK_EVERY_MS = 60_000;
const ACTIVITY_EVERY_MS = 60_000;
const ACTIVITY_EVENTS = ["pointerdown", "keydown", "scroll"];

/**
 * Watches the session while the workspace is open. It leaves for /login once the
 * server says the session ended, reloads if a different account is now signed in,
 * and covers the screen if the server cannot be asked.
 */
export default function SessionGuard({ userId, children }) {
  const [unverified, setUnverified] = useState(false);
  const lastActivity = useRef(0);
  // The account this tab was opened for.
  const openedFor = useRef(userId);

  const check = useCallback(async () => {
    try {
      const user = await authApi.me();
      if (!user) window.location.replace("/login");
      else if (user.id !== openedFor.current) window.location.reload();
      else setUnverified(false);
    } catch {
      setUnverified(true);
    }
  }, []);

  useEffect(() => {
    const onActivity = () => {
      if (Date.now() - lastActivity.current < ACTIVITY_EVERY_MS) return;
      lastActivity.current = Date.now();
      // Check first, so activity never extends a different account's session.
      authApi
        .me()
        .then((user) => (user?.id === openedFor.current ? authApi.activity() : null))
        .then(check, () => setUnverified(true));
    };
    const onVisible = () => document.visibilityState === "visible" && check();

    const timer = setInterval(check, CHECK_EVERY_MS);
    ACTIVITY_EVENTS.forEach((name) => window.addEventListener(name, onActivity, true));
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearInterval(timer);
      ACTIVITY_EVENTS.forEach((name) => window.removeEventListener(name, onActivity, true));
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [check]);

  // The page stays mounted underneath, so unsaved typing is not lost.
  return (
    <>
      {children}
      {unverified && <LockScreen onRetry={check} />}
    </>
  );
}

// A native modal dialog sits above every popup and makes the rest of the page inert.
function LockScreen({ onRetry }) {
  const ref = useRef(null);
  useEffect(() => {
    if (!ref.current.open) ref.current.showModal();
    // Catch Escape before a popup underneath can close and discard what was typed.
    const blockEscape = (event) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopImmediatePropagation();
    };
    window.addEventListener("keydown", blockEscape, true);
    return () => window.removeEventListener("keydown", blockEscape, true);
  }, []);

  return (
    <dialog
      ref={ref}
      role="alertdialog"
      aria-label="Sign-in cannot be verified"
      // Stay open, and keep clicks and keys from reaching a form underneath.
      onCancel={(event) => event.preventDefault()}
      onClose={(event) => event.currentTarget.showModal()}
      onPointerDown={(event) => event.stopPropagation()}
      className="pointer-events-auto fixed inset-0 m-0 h-full max-h-none w-full max-w-none bg-background text-foreground"
    >
      <div className="flex h-full flex-col items-center justify-center gap-4 px-6 text-center">
        <p className="max-w-sm text-sm">
          Your sign-in cannot be verified, so the workspace is hidden. Check your connection.
        </p>
        <Button onClick={onRetry}>Try again</Button>
      </div>
    </dialog>
  );
}
