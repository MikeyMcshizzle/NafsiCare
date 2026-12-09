import { useEffect, useState } from "react";
import { diaryApi } from "@/lib/clinicalApi";
import { clock, dayLabel, dayOf, range } from "@/lib/time";
import {
  Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";

const LABEL = {
  scheduled: "Booked",
  moved: "Moved",
  attended: "Marked attended",
  cancelled: "Cancelled",
  no_show: "Marked no-show",
};

export default function HistoryDialog({ appointment, open, onOpenChange }) {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || !appointment) return;
    setItems(null);
    setError("");
    diaryApi.history(appointment.id).then(setItems).catch((e) => setError(e?.message || "Could not load the history."));
  }, [open, appointment]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">History</DialogTitle>
          <DialogDescription className="text-[12.5px]">Every change, oldest first. Nothing here can be edited.</DialogDescription>
        </DialogHeader>
        {error && <p role="alert" className="text-[12.5px] text-destructive">{error}</p>}
        {!items && !error && <div className="h-16 rounded-xl bg-muted/40" />}
        <ol className="space-y-3">
          {(items || []).map((item, index) => (
            <li key={index} className="rounded-xl border border-border/70 p-3 text-[13px]">
              <p className="font-medium">{LABEL[item.event] || item.event}</p>
              <p className="text-muted-foreground">
                Slot: {dayLabel(dayOf(item.starts_at))}, {range(item.starts_at, item.ends_at)}
              </p>
              <p className="text-[12px] text-muted-foreground">
                Recorded {dayLabel(dayOf(item.at))} at {clock(item.at)}
              </p>
              {item.reason && <p className="mt-1">Reason: {item.reason}</p>}
            </li>
          ))}
        </ol>
      </DialogContent>
    </Dialog>
  );
}
