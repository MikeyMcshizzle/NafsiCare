import { useState } from "react";
import { ArrowUp, Sparkles, Clock } from "lucide-react";
import { queryPatientHistory } from "@/lib/server-fns";
import { cn } from "@/lib/utils";

const SUGGESTIONS = [
  "Summarise this patient's psychiatric history",
  "What medications have been tried, and how did they respond?",
  "What changed in the last six months?",
];

export default function AskPanel({ patientId, onLogged }) {
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const run = async (value) => {
    const text = (value ?? question).trim();
    if (text.length < 2 || busy) return;
    setQuestion(text);
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const response = await queryPatientHistory({ data: { patientId, question: text } });
      setResult(response);
      onLogged?.();
    } catch (askError) {
      setError(askError?.message || "The engine could not answer that just now.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="surface overflow-hidden">
      <div className="border-b border-border/60 bg-[linear-gradient(180deg,hsl(158_26%_97%),hsl(0_0%_100%))] px-5 py-5 sm:px-7">
        <div className="flex items-center gap-2">
          <Sparkles className="h-3.5 w-3.5 text-primary" strokeWidth={1.8} />
          <p className="eyebrow">Ask the history</p>
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            run();
          }}
          className="mt-3"
        >
          <div className="relative rounded-2xl border border-border/80 bg-card shadow-[0_1px_2px_rgba(23,42,44,0.04)] transition-colors focus-within:border-primary/45">
            <textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  run();
                }
              }}
              rows={2}
              maxLength={600}
              placeholder="e.g. Has she ever been hospitalised, and on what grounds?"
              className="w-full resize-none rounded-2xl bg-transparent px-4 py-3.5 pr-14 text-[14px] leading-relaxed outline-none placeholder:text-muted-foreground/70"
            />
            <button
              type="submit"
              disabled={busy || question.trim().length < 2}
              aria-label="Ask"
              className={cn(
                "absolute bottom-3 right-3 flex h-9 w-9 items-center justify-center rounded-xl transition-all",
                busy || question.trim().length < 2
                  ? "bg-muted text-muted-foreground/50"
                  : "bg-primary text-primary-foreground hover:-translate-y-px",
              )}
            >
              <ArrowUp className="h-4 w-4" strokeWidth={2.2} />
            </button>
          </div>
        </form>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => run(suggestion)}
              disabled={busy}
              className="rounded-full border border-border/70 bg-card/70 px-2.5 py-1 text-[11.5px] text-muted-foreground transition-colors hover:border-primary/30 hover:text-foreground disabled:opacity-50"
            >
              {suggestion}
            </button>
          ))}
        </div>
      </div>

      <div className="px-5 py-5 sm:px-7">
        {busy && (
          <div className="space-y-2.5">
            <div className="flex items-center gap-2 text-[12px] text-muted-foreground">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
              Reading the indexed history…
            </div>
            <div className="h-2.5 w-full animate-pulse rounded-full bg-muted" />
            <div className="h-2.5 w-11/12 animate-pulse rounded-full bg-muted" />
            <div className="h-2.5 w-9/12 animate-pulse rounded-full bg-muted" />
          </div>
        )}

        {error && <p className="text-[12.5px] text-destructive">{error}</p>}

        {!busy && !error && !result && (
          <p className="text-[12.5px] leading-relaxed text-muted-foreground">
            Answers are drawn only from this patient's indexed documents and notes. Every question is logged
            in the audit trail.
          </p>
        )}

        {result && (
          <div className="space-y-5">
            <div>
              <p className="eyebrow">Summary</p>
              <div className="mt-2 space-y-3 text-[13.5px] leading-[1.75] text-foreground/90">
                {result.answer.split(/\n{2,}/).map((paragraph, index) => (
                  <p key={index}>{paragraph}</p>
                ))}
              </div>
            </div>

            {result.timeline?.length > 0 && (
              <div>
                <p className="eyebrow">Timeline</p>
                <ol className="mt-3 space-y-0">
                  {result.timeline.map((item, index) => (
                    <li key={index} className="relative flex gap-3.5 pb-4 last:pb-0">
                      <div className="flex flex-col items-center">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary/70" />
                        {index < result.timeline.length - 1 && <span className="mt-1 w-px flex-1 bg-border" />}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="font-mono text-[11px] tracking-tight text-muted-foreground">
                          {item.date || "undated"}
                        </p>
                        <p className="mt-0.5 text-[13px] leading-relaxed text-foreground/90">{item.event}</p>
                        {item.source && (
                          <p className="mt-1 text-[11px] text-muted-foreground/80">{item.source}</p>
                        )}
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            )}

            {result.coverage && (
              <p className="rounded-xl bg-muted/60 px-3.5 py-2.5 text-[12px] leading-relaxed text-muted-foreground">
                {result.coverage}
              </p>
            )}

            <div className="flex items-center gap-1.5 text-[11px] text-muted-foreground/70">
              <Clock className="h-3 w-3" />
              {result.chunksUsed} excerpt{result.chunksUsed === 1 ? "" : "s"} consulted
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
