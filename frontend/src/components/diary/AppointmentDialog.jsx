import { useEffect, useState } from "react";
import { diaryApi } from "@/lib/clinicalApi";
import { instant } from "@/lib/time";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";

const SELECT =
  "h-9 w-full rounded-md border border-input bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring";
const PRESETS = [30, 45, 60];

// Books one appointment, or one a week for several weeks. Times are Nairobi time.
export default function AppointmentDialog({ open, onOpenChange, patients, defaultDay, defaultPatientId, onBooked }) {
  const [patientId, setPatientId] = useState("");
  const [day, setDay] = useState("");
  const [time, setTime] = useState("09:00");
  const [minutes, setMinutes] = useState(45);
  const [kind, setKind] = useState("follow_up");
  const [group, setGroup] = useState(false);
  const [groupNote, setGroupNote] = useState("");
  const [repeat, setRepeat] = useState(false);
  const [weeks, setWeeks] = useState(4);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setPatientId(defaultPatientId ? String(defaultPatientId) : "");
    setDay(defaultDay || "");
    setTime("09:00");
    setMinutes(45);
    setKind("follow_up");
    setGroup(false);
    setGroupNote("");
    setRepeat(false);
    setWeeks(4);
    setError("");
  }, [open, defaultDay, defaultPatientId]);

  const submit = async (event) => {
    event.preventDefault();
    const length = Number(minutes);
    const count = repeat ? Number(weeks) : 1;
    if (!patientId) return setError("Choose a patient.");
    if (!day || !time) return setError("Choose a date and a time.");
    if (!Number.isInteger(length) || length < 5 || length > 480) return setError("Length must be 5 to 480 minutes.");
    if (group && groupNote.trim().length < 5) return setError("Explain the group session in a few words.");
    if (repeat && (!Number.isInteger(count) || count < 2 || count > 26)) {
      return setError("Weekly sessions must be 2 to 26 in total.");
    }
    setSaving(true);
    setError("");
    try {
      const booked = await diaryApi.book({
        patient_id: Number(patientId),
        starts_at: instant(day, time),
        minutes: length,
        kind,
        is_group: group,
        group_note: group ? groupNote.trim() : null,
        repeat_weeks: count,
      });
      onOpenChange(false);
      onBooked?.(booked);
    } catch (submitError) {
      setError(submitError?.message || "Could not book this appointment.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">Book an appointment</DialogTitle>
          <DialogDescription className="text-[12.5px]">
            Times are Nairobi time. Changes you make later are added to a history, never overwritten.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="appt_patient" className="text-[12px]">Patient</Label>
            <select id="appt_patient" className={SELECT} value={patientId} onChange={(e) => setPatientId(e.target.value)}>
              <option value="">Choose a patient…</option>
              {patients.map((p) => (
                <option key={p.id} value={p.id}>{p.full_name}</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="appt_day" className="text-[12px]">Date</Label>
              <Input id="appt_day" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="appt_time" className="text-[12px]">Start time</Label>
              <Input id="appt_time" type="time" value={time} onChange={(e) => setTime(e.target.value)} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="appt_minutes" className="text-[12px]">Length (minutes)</Label>
            <div className="flex items-center gap-2">
              {PRESETS.map((m) => (
                <Button key={m} type="button" size="sm" variant={Number(minutes) === m ? "default" : "outline"} onClick={() => setMinutes(m)}>
                  {m}
                </Button>
              ))}
              <Input id="appt_minutes" type="number" min={5} max={480} className="w-24" value={minutes} onChange={(e) => setMinutes(e.target.value)} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="appt_kind" className="text-[12px]">Type</Label>
            <select id="appt_kind" className={SELECT} value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="follow_up">Follow-up</option>
              <option value="first">First visit</option>
            </select>
          </div>

          <div className="space-y-2 rounded-xl border border-border/70 p-3">
            <label className="flex items-center gap-2 text-[13px]">
              <input type="checkbox" checked={group} onChange={(e) => setGroup(e.target.checked)} />
              This is a group session (may overlap other appointments)
            </label>
            {group && (
              <div className="space-y-1.5">
                <Label htmlFor="appt_group_note" className="text-[12px]">Short explanation (required)</Label>
                <Textarea id="appt_group_note" rows={2} maxLength={300} value={groupNote} onChange={(e) => setGroupNote(e.target.value)} placeholder="For example: family session with both parents" />
              </div>
            )}
          </div>

          <div className="space-y-2 rounded-xl border border-border/70 p-3">
            <label className="flex items-center gap-2 text-[13px]">
              <input type="checkbox" checked={repeat} onChange={(e) => setRepeat(e.target.checked)} />
              Repeat every week
            </label>
            {repeat && (
              <div className="flex items-center gap-2 text-[13px]">
                <Label htmlFor="appt_weeks" className="text-[12px]">Total weekly sessions</Label>
                <Input id="appt_weeks" type="number" min={2} max={26} className="w-20" value={weeks} onChange={(e) => setWeeks(e.target.value)} />
                <span className="text-[12px] text-muted-foreground">including this one. If any week clashes, nothing is booked.</span>
              </div>
            )}
          </div>

          {error && <p role="alert" className="text-[12.5px] text-destructive">{error}</p>}

          <DialogFooter className="gap-2 pt-1">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={saving}>Cancel</Button>
            <Button type="submit" disabled={saving}>{saving ? "Booking…" : repeat ? "Book weekly sessions" : "Book"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
