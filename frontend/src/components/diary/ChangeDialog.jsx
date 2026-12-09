import { useEffect, useState } from "react";
import { diaryApi } from "@/lib/clinicalApi";
import { clock, dayOf, instant, range } from "@/lib/time";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";

const TITLES = {
  move: "Move appointment",
  cancel: "Cancel appointment",
  attended: "Mark as attended",
  no_show: "Mark as no-show",
};
const EVENT = { move: "moved", cancel: "cancelled", attended: "attended", no_show: "no_show" };

// Adds one entry to an appointment's history. Correcting an earlier entry needs a reason.
export default function ChangeDialog({ appointment, mode, open, onOpenChange, onDone }) {
  const [day, setDay] = useState("");
  const [time, setTime] = useState("");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const correction = appointment && appointment.status !== "scheduled" && mode !== "move";

  useEffect(() => {
    if (!open || !appointment) return;
    setDay(dayOf(appointment.starts_at));
    setTime(clock(appointment.starts_at));
    setReason("");
    setError("");
  }, [open, appointment]);

  if (!appointment || !mode) return null;

  const submit = async (event) => {
    event.preventDefault();
    if (correction && reason.trim().length < 3) return setError("Say briefly why you are correcting this.");
    const body = { event: EVENT[mode], reason: reason.trim() || null };
    if (mode === "move") {
      if (!day || !time) return setError("Choose a date and a time.");
      body.starts_at = instant(day, time);
    }
    setSaving(true);
    setError("");
    try {
      const saved = await diaryApi.change(appointment.id, body);
      onOpenChange(false);
      onDone?.(saved);
    } catch (submitError) {
      setError(submitError?.message || "Could not save this change.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="rounded-2xl sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">{TITLES[mode]}</DialogTitle>
          <DialogDescription className="text-[12.5px]">
            {appointment.patient_name}, {range(appointment.starts_at, appointment.ends_at)}.
            {" "}This is added to the history. The earlier entry stays on record.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          {mode === "move" && (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="move_day" className="text-[12px]">New date</Label>
                <Input id="move_day" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="move_time" className="text-[12px]">New start time</Label>
                <Input id="move_time" type="time" value={time} onChange={(e) => setTime(e.target.value)} />
              </div>
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="change_reason" className="text-[12px]">
              {correction ? "Reason (required)" : "Reason (optional)"}
            </Label>
            <Textarea id="change_reason" rows={2} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
          {error && <p role="alert" className="text-[12.5px] text-destructive">{error}</p>}
          <DialogFooter className="gap-2">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={saving}>Back</Button>
            <Button type="submit" disabled={saving}>{saving ? "Saving…" : "Save"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
