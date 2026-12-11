import { useState } from "react";
import { toast } from "sonner";
import { AlertTriangle, NotebookPen, Plus } from "lucide-react";
import { clinicalApi } from "@/lib/clinicalApi";
import { useFlags } from "@/lib/FlagsContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { formatDate } from "@/lib/patient";
import FindingDialog from "@/components/differential/FindingDialog";

const REASONS = {
  wrong_patient: "Wrong patient",
  wrong_content: "Wrong content",
  duplicate: "Duplicate",
};

// What the risk screen found. "No match" is not an assessment that the person is safe.
function Screening({ screening }) {
  if (screening.urgent) {
    const failed = screening.status === "failed";
    return (
      <div role="alert" className="mt-2 rounded-xl border border-destructive/50 bg-destructive/5 px-3 py-2.5">
        <p className="flex items-center gap-1.5 text-[12px] font-semibold uppercase tracking-[0.1em] text-destructive">
          <AlertTriangle className="h-3.5 w-3.5" />
          Urgent
        </p>
        <p className="mt-1 text-[12.5px] leading-relaxed">
          {failed
            ? "This note could not be screened. Read it for risk yourself."
            : "This note contains language on the risk list. Review it now."}
        </p>
        {screening.matches.map((match, index) => (
          <p key={index} className="mt-1 text-[12px] italic text-foreground/80">
            “{match.excerpt}”
          </p>
        ))}
        {!screening.list_approved && !failed && (
          <p className="mt-1 text-[11px] text-muted-foreground">
            The term list is a placeholder and has not been approved by a clinician.
          </p>
        )}
        <p className="mt-1 text-[11px] text-muted-foreground">
          Respond under Urgent flags.
        </p>
      </div>
    );
  }
  const text =
    screening.status === "no_match"
      ? "No listed term matched. This is not an assessment of risk."
      : "Not screened (saved before the risk screen existed).";
  return <p className="mt-2 text-[11px] text-muted-foreground">{text}</p>;
}


export default function NotesSection({ patientId, notes, onChanged }) {
  const { refresh: refreshFlags } = useFlags();
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [sessionDate, setSessionDate] = useState("");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [recording, setRecording] = useState(null);
  const [marking, setMarking] = useState(null);
  const [markReason, setMarkReason] = useState("wrong_patient");
  const [markText, setMarkText] = useState("");
  const [markError, setMarkError] = useState("");

  const reset = () => {
    setTitle("");
    setSessionDate("");
    setContent("");
    setError("");
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!content.trim()) {
      setError("Write something in the note.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const note = await clinicalApi.createNote(patientId, {
        session_date: sessionDate || new Date().toLocaleDateString("en-CA"),
        title: title.trim() || "Session note",
        content: content.trim(),
      });
      refreshFlags(); // Show the urgent banner now, not at the next check.
      if (note.screening.urgent) toast.error("Urgent: review this note now");
      else toast.success("Session note saved");
      setOpen(false);
      reset();
      onChanged?.();
    } catch (saveError) {
      setError(saveError?.message || "Could not save this note.");
    } finally {
      setSaving(false);
    }
  };

  const submitMark = async (event) => {
    event.preventDefault();
    if (!markText.trim()) {
      setMarkError("Say what was wrong.");
      return;
    }
    setSaving(true);
    setMarkError("");
    try {
      await clinicalApi.markNote(patientId, marking.id, {
        reason: markReason,
        explanation: markText.trim(),
      });
      setMarking(null);
      setMarkText("");
      toast.success("Note marked as wrong. The original stays on record.");
      onChanged?.();
    } catch (markFailure) {
      setMarkError(markFailure?.message || "Could not mark this note.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="surface overflow-hidden">
      <div className="flex items-center justify-between border-b border-border/60 px-5 py-4 sm:px-6">
        <div>
          <h2 className="text-[13.5px] font-medium tracking-tight">Session notes</h2>
          <p className="mt-0.5 text-[11.5px] text-muted-foreground">
            Saved notes cannot be edited or deleted. A wrong note can be marked.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-border/70 bg-card px-3 py-1.5 text-[12px] font-medium transition-colors hover:border-primary/30"
        >
          <Plus className="h-3.5 w-3.5" strokeWidth={2} />
          Add note
        </button>
      </div>

      {notes.length === 0 ? (
        <div className="flex flex-col items-center px-6 py-12 text-center">
          <NotebookPen className="h-5 w-5 text-muted-foreground/50" strokeWidth={1.6} />
          <p className="mt-3 text-[13px] font-medium">No session notes yet</p>
          <p className="mt-1 max-w-xs text-[11.5px] leading-relaxed text-muted-foreground">
            Log what happened in a session. It is screened for risk language when saved.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-border/50">
          {notes.map((note) => (
            <li
              key={note.id}
              id={`note-${note.id}`}
              className="group scroll-mt-28 px-5 py-4 transition-colors sm:px-6"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-[13.5px] font-medium">{note.title || "Session note"}</p>
                  <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                    {formatDate(note.session_date || note.created_date)}
                  </p>
                </div>
                {!note.mark && (
                  <button
                    type="button"
                    onClick={() => setRecording(note)}
                    className="shrink-0 rounded-lg px-2 py-1 text-[11px] text-muted-foreground transition-colors hover:text-foreground"
                  >
                    Record finding
                  </button>
                )}
                {!note.mark && (
                  <button
                    type="button"
                    onClick={() => {
                      setMarking(note);
                      setMarkError("");
                    }}
                    className="shrink-0 rounded-lg px-2 py-1 text-[11px] text-muted-foreground transition-colors hover:text-foreground"
                  >
                    Mark as wrong
                  </button>
                )}
              </div>
              {note.mark && (
                <p className="mt-2 rounded-lg bg-muted px-3 py-2 text-[12px]">
                  <span className="font-medium">Marked wrong: {REASONS[note.mark.reason]}.</span>{" "}
                  {note.mark.explanation}
                </p>
              )}
              <p className="mt-2 whitespace-pre-line text-[12.5px] leading-relaxed text-foreground/75">
                {note.content_text}
              </p>
              <Screening screening={note.screening} />
            </li>
          ))}
        </ul>
      )}

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-lg">
          <DialogHeader>
            <DialogTitle className="font-display text-2xl">New session note</DialogTitle>
            <DialogDescription className="text-[12.5px]">
              Free text. It is screened for risk language when saved. Saved notes cannot be edited.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={submit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="note-title" className="text-[12px]">
                  Title
                </Label>
                <Input
                  id="note-title"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="Review · medication check"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="note-date" className="text-[12px]">
                  Session date
                </Label>
                <Input
                  id="note-date"
                  type="date"
                  value={sessionDate}
                  onChange={(event) => setSessionDate(event.target.value)}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="note-content" className="text-[12px]">
                Note
              </Label>
              <Textarea
                id="note-content"
                value={content}
                onChange={(event) => setContent(event.target.value)}
                placeholder="Presenting state, observations, medication changes, plan…"
                className="min-h-[180px] resize-y text-[13px] leading-relaxed"
              />
            </div>

            {error && <p className="text-[12.5px] text-destructive">{error}</p>}

            <DialogFooter className="gap-2">
              <Button type="button" variant="ghost" onClick={() => setOpen(false)} disabled={saving}>
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Save note"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <FindingDialog
        patientId={patientId}
        note={recording}
        onOpenChange={(value) => !value && setRecording(null)}
      />

      <Dialog open={marking !== null} onOpenChange={(value) => !value && setMarking(null)}>
        <DialogContent className="rounded-2xl sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-display text-2xl">Mark note as wrong</DialogTitle>
            <DialogDescription className="text-[12.5px]">
              Only the author can do this. The note stays on record and the mark cannot be undone.
              If it raised an urgent flag, the flag stays open.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={submitMark} className="space-y-4">
            <Select value={markReason} onValueChange={setMarkReason}>
              <SelectTrigger aria-label="Reason">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(REASONS).map(([value, label]) => (
                  <SelectItem key={value} value={value}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Textarea
              value={markText}
              onChange={(event) => setMarkText(event.target.value)}
              maxLength={500}
              aria-label="What was wrong"
              placeholder="What was wrong?"
            />
            {markError && (
              <p role="alert" className="text-[12.5px] text-destructive">
                {markError}
              </p>
            )}
            <DialogFooter className="gap-2">
              <Button type="button" variant="ghost" onClick={() => setMarking(null)} disabled={saving}>
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Mark as wrong"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  );
}
