import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { hoursApi } from "@/lib/clinicalApi";

// The time of day (Nairobi) when ignored flags are listed in one reminder.
export default function WorkingHours() {
  const [value, setValue] = useState("");
  const [saved, setSaved] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    hoursApi
      .get()
      .then(({ end_time }) => {
        setValue(end_time);
        setSaved(end_time);
      })
      .catch((failure) => setError(failure?.message || "Could not load your working hours."));
  }, []);

  const save = async (event) => {
    event.preventDefault();
    setError("");
    try {
      const { end_time } = await hoursApi.set(value);
      setSaved(end_time);
      toast.success("End of working day saved");
    } catch (failure) {
      setError(failure?.message || "Could not save.");
    }
  };

  return (
    <form onSubmit={save} className="surface flex flex-wrap items-end gap-3 px-5 py-4">
      <div className="space-y-1">
        <label htmlFor="end-time" className="text-[12px] font-medium">
          End of your working day (Nairobi time)
        </label>
        <p className="text-[11.5px] text-muted-foreground">
          At this time you get one reminder listing every flag you ignored that day. Default 17:00.
        </p>
        <Input id="end-time" type="time" value={value} onChange={(e) => setValue(e.target.value)} className="w-32" />
      </div>
      <Button type="submit" size="sm" disabled={!value || value === saved}>
        Save
      </Button>
      {error && (
        <p role="alert" className="w-full text-[12.5px] text-destructive">
          {error}
        </p>
      )}
    </form>
  );
}
