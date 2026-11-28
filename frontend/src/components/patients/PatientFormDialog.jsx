import { useEffect, useState } from "react";
import { base44 } from "@/api/base44Client";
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
import { GENDER_LABELS, PATIENT_STATUS_LABELS } from "@/lib/patient";

const BLANK = {
  full_name: "",
  date_of_birth: "",
  mrn: "",
  gender: "undisclosed",
  status: "active",
  notes: "",
};

export default function PatientFormDialog({ open, onOpenChange, patient, onSaved }) {
  const [form, setForm] = useState(BLANK);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm(
      patient
        ? {
            full_name: patient.full_name ?? "",
            date_of_birth: patient.date_of_birth ?? "",
            mrn: patient.mrn ?? "",
            gender: patient.gender ?? "undisclosed",
            status: patient.status ?? "active",
            notes: patient.notes ?? "",
          }
        : BLANK,
    );
  }, [open, patient]);

  const update = (key, value) => setForm((current) => ({ ...current, [key]: value }));

  const submit = async (event) => {
    event.preventDefault();
    if (!form.full_name.trim()) {
      setError("A full name is required.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const payload = {
        full_name: form.full_name.trim(),
        date_of_birth: form.date_of_birth || null,
        mrn: form.mrn.trim(),
        gender: form.gender,
        status: form.status,
        notes: form.notes.trim(),
      };
      const saved = patient
        ? await base44.entities.Patient.update(patient.id, payload)
        : await base44.entities.Patient.create(payload);
      onOpenChange(false);
      onSaved?.(saved);
    } catch (submitError) {
      setError(submitError?.message || "Could not save this patient.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">
            {patient ? "Edit patient" : "New patient"}
          </DialogTitle>
          <DialogDescription className="text-[12.5px]">
            {patient
              ? "Update the identifying details on this chart."
              : "Add a patient to your panel. Only you can see this record."}
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="full_name" className="text-[12px]">
              Full name
            </Label>
            <Input
              id="full_name"
              value={form.full_name}
              onChange={(event) => update("full_name", event.target.value)}
              placeholder="e.g. Amara Okonkwo"
              autoFocus
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="date_of_birth" className="text-[12px]">
                Date of birth
              </Label>
              <Input
                id="date_of_birth"
                type="date"
                value={form.date_of_birth ?? ""}
                onChange={(event) => update("date_of_birth", event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="mrn" className="text-[12px]">
                MRN
              </Label>
              <Input
                id="mrn"
                value={form.mrn}
                onChange={(event) => update("mrn", event.target.value)}
                placeholder="External identifier"
                className="font-mono text-[13px]"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label className="text-[12px]">Gender</Label>
              <Select value={form.gender} onValueChange={(value) => update("gender", value)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {Object.entries(GENDER_LABELS).map(([value, label]) => (
                    <SelectItem key={value} value={value}>
                      {label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label className="text-[12px]">Status</Label>
              <Select value={form.status} onValueChange={(value) => update("status", value)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {Object.entries(PATIENT_STATUS_LABELS).map(([value, label]) => (
                    <SelectItem key={value} value={value}>
                      {label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="notes" className="text-[12px]">
              Notes
            </Label>
            <Textarea
              id="notes"
              value={form.notes}
              onChange={(event) => update("notes", event.target.value)}
              placeholder="Presenting concern, referral context, anything worth keeping at hand."
              className="min-h-[90px] resize-y text-[13px]"
            />
          </div>

          {error && <p className="text-[12.5px] text-destructive">{error}</p>}

          <DialogFooter className="gap-2 pt-1">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={saving}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : patient ? "Save changes" : "Create patient"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}