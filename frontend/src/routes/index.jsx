import { createFileRoute, Link } from "@tanstack/react-router";
import NafsiLogo from "@/components/NafsiLogo";
import { Button } from "@/components/ui/button";

export const Route = createFileRoute("/")({ component: LandingPage });

function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between px-6 py-5">
        <span className="flex items-center gap-2.5">
          <NafsiLogo className="h-9 w-9" />
          <span className="font-display text-[22px] leading-none">NafsiCare</span>
        </span>
        <Button asChild variant="outline">
          <Link to="/login">Sign in</Link>
        </Button>
      </header>

      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center px-6 py-16 text-center">
        <p className="eyebrow">Decision support for clinical psychologists</p>
        <h1 className="mt-6 font-display text-5xl leading-[1.08] sm:text-7xl">
          <span className="block">Your patient.</span>
          <span className="block">Your hypothesis.</span>
          <span className="block text-primary">Your diagnosis.</span>
        </h1>
        <Button asChild className="mt-10 h-12 px-8">
          <Link to="/login">Sign in</Link>
        </Button>
        <p className="mt-4 text-sm text-muted-foreground">Accounts are by invitation.</p>
      </main>

      <footer className="mx-auto w-full max-w-3xl px-6 pb-8 text-center text-xs leading-relaxed text-muted-foreground">
        Prototype for demonstration with synthetic data only. Do not enter real patient information. Not for
        patient use or emergencies.
      </footer>
    </div>
  );
}
