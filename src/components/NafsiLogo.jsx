import { cn } from "@/lib/utils";

/**
 * The Nafsi Engine mark: a circular badge holding the clinical pulse glyph.
 * Colour and size come from the surrounding classes so it adapts to context.
 */
export default function NafsiLogo({ className }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "relative flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground",
        "ring-1 ring-inset ring-primary-foreground/20",
        className,
      )}
    >
      <svg
        viewBox="0 0 32 32"
        className="h-[62%] w-[62%]"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M5 16h4.8l2.9-7.6 4.6 15.2 3.1-7.6 1.9 3.1H27" />
      </svg>
    </span>
  );
}