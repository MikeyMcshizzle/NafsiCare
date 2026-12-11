import { useEffect, useState } from "react";
import { engineApi } from "@/lib/clinicalApi";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";

// Rejecting keeps the finding on record. It only stops it counting.
export default function RejectDialog({ patientId, finding, onOpenChange, onDone }) {
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setReason("");
    setError("");
  }, [finding]);

  if (!finding) return null;

  const submit = async (event) => {
    event.preventDefault();
    if (reason.trim().length < 3) return setError("Say briefly why (at least 3 characters).");
    setSaving(true);
    setError("");
    try {
      await engineApi.rejectFinding(patientId, finding.id, reason.trim());
      onOpenChange(false);
      onDone?.();
    } catch (failure) {
      setError(failure?.message || "Could not reject this finding.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent className="rounded-2xl sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">Reject this finding</DialogTitle>
          <DialogDescription className="text-[12.5px]">
            It stays on record with your reason, but no checklist will count it. This cannot be undone.
          </DialogDescription>
        </DialogHeader>
        <p className="rounded-lg bg-muted px-3 py-2 text-[12px] italic">“{finding.quote}”</p>
        <form onSubmit={submit} className="space-y-4">
          <Textarea
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={300}
            aria-label="Why reject this finding"
            placeholder="Why is this finding wrong?"
          />
          {error && <p role="alert" className="text-[12.5px] text-destructive">{error}</p>}
          <DialogFooter className="gap-2">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={saving}>Cancel</Button>
            <Button type="submit" disabled={saving}>{saving ? "Saving…" : "Reject finding"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
