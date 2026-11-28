import { useState } from "react";
import { toast } from "sonner";
import { NotebookPen, Plus, Trash2 } from "lucide-react";
import { base44 } from "@/api/base44Client";
import { deleteSessionNote, ingestSessionNote } from "@/lib/server-fns";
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
import { formatDate } from "@/lib/patient";

export default function NotesSection({ patientId, notes, onChanged }) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [sessionDate, setSessionDate] = useState("");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const reset = () => {
    setTitle("");
    setSessionDate("");
    setContent("");
    setError("");
  };

  const submit = async (event) => {
    event.preventDefault();
    if (content.trim().length < 10) {
      setError("Write at least a sentence so the note is searchable.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const note = await base44.entities.SessionNote.create({
        patient_id: patientId,
        title: title.trim() || "Session note",
        session_date: sessionDate || new Date().toISOString().slice(0, 10),
        content_text: content.trim(),
        ingest_status: "processing",
      });
      await ingestSessionNote({ data: { noteId: note.id } });
      toast.success("Session note added to the history");
      setOpen(false);
      reset();
      onChanged?.();
    } catch (saveError) {
      setError(saveError?.message || "Could not save this note.");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (note) => {
    try {
      await deleteSessionNote({ data: { noteId: note.id } });
      toast.success("Note removed");
    } catch (removeError) {
      toast.error(removeError?.message || "Could not remove that note");
    } finally {
      onChanged?.();
    }
  };

  return (
    <section className="surface overflow-hidden">
      <div className="flex items-center justify-between border-b border-border/60 px-5 py-4 sm:px-6">
        <div>
          <h2 className="text-[13.5px] font-medium tracking-tight">Session notes</h2>
          <p className="mt-0.5 text-[11.5px] text-muted-foreground">
            Written in the chart and indexed with everything else.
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
            Log what happened in a session and it becomes part of the searchable history.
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
                <button
                  type="button"
                  onClick={() => remove(note)}
                  title="Remove note"
                  aria-label="Remove note"
                  className="shrink-0 rounded-lg p-1.5 text-muted-foreground/50 transition-colors hover:text-destructive"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
              <p className="mt-2 line-clamp-4 whitespace-pre-line text-[12.5px] leading-relaxed text-foreground/75">
                {note.content_text}
              </p>
            </li>
          ))}
        </ul>
      )}

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-lg">
          <DialogHeader>
            <DialogTitle className="font-display text-2xl">New session note</DialogTitle>
            <DialogDescription className="text-[12.5px]">
              Free text — it is split into chunks and searchable immediately.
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
                {saving ? "Indexing…" : "Save note"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  );
}
