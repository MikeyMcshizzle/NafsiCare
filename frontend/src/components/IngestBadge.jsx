import { cn } from "@/lib/utils";

const STYLES = {
  processing: { dot: "bg-[hsl(38_78%_52%)] animate-pulse", text: "text-[hsl(32_70%_32%)]", bg: "bg-[hsl(42_80%_94%)]", label: "Processing" },
  ingested: { dot: "bg-[hsl(155_45%_40%)]", text: "text-[hsl(158_45%_26%)]", bg: "bg-[hsl(155_38%_93%)]", label: "Indexed" },
  failed: { dot: "bg-destructive", text: "text-destructive", bg: "bg-destructive/10", label: "Failed" },
};

export default function IngestBadge({ status = "processing", className }) {
  const style = STYLES[status] ?? STYLES.processing;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.1em]",
        style.bg,
        style.text,
        className,
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", style.dot)} />
      {style.label}
    </span>
  );
}