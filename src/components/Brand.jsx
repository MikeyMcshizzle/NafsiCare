import NafsiLogo from "@/components/NafsiLogo";
import { cn } from "@/lib/utils";

export default function Brand({ size = "md", className }) {
  const compact = size === "sm";
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <NafsiLogo className={compact ? "h-8 w-8" : "h-10 w-10"} />
      <span
        className={cn(
          "font-display leading-none tracking-tight",
          compact ? "text-[16px]" : "text-[21px]",
        )}
      >
        Nafsi Engine
      </span>
    </span>
  );
}