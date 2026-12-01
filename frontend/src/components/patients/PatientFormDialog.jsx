import { useEffect, useState } from "react";
import { clinicalApi } from "@/lib/clinicalApi";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

// Creates a patient. The backend stores a name and date of birth only; editing a patient
// is not available yet.
export default function PatientFormDialog({ open, onOpenChange, onSaved }) {
  const [name, setName] = useState("");
  const [birth, setBirth] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setName("");
    setBirth("");
    setError("");
  }, [open]);

  const submit = async (event) => {
    event.preventDefault();
    if (!name.trim()) {
      setError("A full name is required.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const saved = await clinicalApi.createPatient({
        full_name: name.trim(),
        date_of_birth: birth || null,
      });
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
          <DialogTitle className="font-display text-2xl">New patient</DialogTitle>
          <DialogDescription className="text-[12.5px]">
            Add a patient to your panel. Only you can see this record. Use synthetic data only
            until the system has passed its release checks.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="full_name" className="text-[12px]">
              Full name
            </Label>
            <Input
              id="full_name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={200}
              autoFocus
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="date_of_birth" className="text-[12px]">
              Date of birth
            </Label>
            <Input
              id="date_of_birth"
              type="date"
              value={birth}
              onChange={(event) => setBirth(event.target.value)}
            />
          </div>

          {error && (
            <p role="alert" className="text-[12.5px] text-destructive">
              {error}
            </p>
          )}

          <DialogFooter className="gap-2 pt-1">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={saving}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : "Create patient"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
