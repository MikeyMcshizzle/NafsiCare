import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { engineApi } from "@/lib/clinicalApi";
import { PRESENCE, SUBJECT, TIMING, labelOptions, quoteInNote } from "@/lib/engine";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";

function Pick({ id, label, value, onChange, options }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className="text-[12px]">{label}</Label>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger id={id} aria-label={label}><SelectValue /></SelectTrigger>
        <SelectContent>
          {Object.entries(options).map(([key, text]) => <SelectItem key={key} value={key}>{text}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
}

// The clinician records one finding from a saved note. The quote must be the note's own words.
export default function FindingDialog({ patientId, note, onOpenChange, onDone }) {
  const [options, setOptions] = useState(null);
  const [label, setLabel] = useState("");
  const [presence, setPresence] = useState("present");
  const [subject, setSubject] = useState("client");
  const [timing, setTiming] = useState("current");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [quote, setQuote] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const textRef = useRef(null);

  useEffect(() => {
    if (!note) return;
    setLabel(""); setPresence("present"); setSubject("client"); setTiming("current");
    setStart(""); setEnd(""); setQuote(""); setError(""); setOptions(null);
    let current = true;
    engineApi.differential(patientId)
      .then((d) => current && setOptions(labelOptions(d)))
      .catch((failure) => current && setError(failure?.message || "Could not load the checklist labels."));
    return () => { current = false; };
  }, [note, patientId]);

  if (!note) return null;

  // Selecting words in the note copies them into the quote box.
  const pickSelection = () => {
    const selection = window.getSelection();
    const text = selection?.toString().trim();
    if (text && textRef.current?.contains(selection.anchorNode) && textRef.current.contains(selection.focusNode)) {
      setQuote(text.slice(0, 500));
    }
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!label) return setError("Choose what this finding is about.");
    if (!quoteInNote(quote, note.content_text)) return setError("The quote must be words from the note, copied exactly.");
    if (start && end && end < start) return setError("The end of the period cannot be before its start.");
    setSaving(true);
    setError("");
    try {
      await engineApi.addFinding(patientId, note.id, {
        label, presence, subject, timing, quote,
        period_start: start || null, period_end: end || null,
      });
      toast.success("Finding recorded");
      onOpenChange(false);
      onDone?.();
    } catch (failure) {
      setError(failure?.message || "Could not record this finding.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-xl">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">Record a finding</DialogTitle>
          <DialogDescription className="text-[12.5px]">
            Select the words in the note that show it. The quote must match the note exactly.
            A finding cannot be edited. You can reject it later.
          </DialogDescription>
        </DialogHeader>

        <div
          ref={textRef}
          onMouseUp={pickSelection}
          onKeyUp={pickSelection}
          aria-label="Note text. Select words to quote them."
          className="max-h-40 overflow-y-auto whitespace-pre-line rounded-lg bg-muted px-3 py-2 text-[12.5px] leading-relaxed"
        >
          {note.content_text}
        </div>

        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="finding-label" className="text-[12px]">What is this about?</Label>
            <Select value={label} onValueChange={setLabel} disabled={!options}>
              <SelectTrigger id="finding-label" aria-label="What is this about">
                <SelectValue placeholder={options ? "Choose a checklist item" : "Loading…"} />
              </SelectTrigger>
              <SelectContent>
                {(options ?? []).map((o) => <SelectItem key={o.label} value={o.label}>{o.text}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Pick id="finding-presence" label="Is it" value={presence} onChange={setPresence} options={PRESENCE} />
            <Pick id="finding-subject" label="About" value={subject} onChange={setSubject} options={SUBJECT} />
            <Pick id="finding-timing" label="When" value={timing} onChange={setTiming} options={TIMING} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="finding-start" className="text-[12px]">Started (optional)</Label>
              <Input id="finding-start" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="finding-end" className="text-[12px]">Ended (optional)</Label>
              <Input id="finding-end" type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="finding-quote" className="text-[12px]">Quote from the note</Label>
            <Textarea id="finding-quote" value={quote} onChange={(e) => setQuote(e.target.value)} maxLength={500} className="min-h-[70px]" />
          </div>
          {error && <p role="alert" className="text-[12.5px] text-destructive">{error}</p>}
          <DialogFooter className="gap-2">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={saving}>Cancel</Button>
            <Button type="submit" disabled={saving || !options}>{saving ? "Saving…" : "Record finding"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
