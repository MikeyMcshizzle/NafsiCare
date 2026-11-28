import { useCallback, useState } from "react";
import { base44 } from "@/api/base44Client";
import { runNafsiEngine } from "@/lib/server-fns";

/**
 * Drives the differential review for one chart: runs the engine, tracks the
 * clinician's selection and persists the committed review on DiagnosisReview.
 */
export default function useNafsiEngine(patientId) {
  const [open, setOpen] = useState(false);
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [review, setReview] = useState(null);
  const [selectedRank, setSelectedRank] = useState(null);

  const start = useCallback(async () => {
    setOpen(true);
    setRunning(true);
    setError("");
    try {
      const result = await runNafsiEngine({ data: { patientId } });
      if (!result?.ok) {
        setError(result?.error || "The engine could not complete.");
        return;
      }
      setReview(result.review);
      setSelectedRank(null);
    } catch (runError) {
      setError(runError?.message || "The engine could not complete.");
    } finally {
      setRunning(false);
    }
  }, [patientId]);

  const close = useCallback(() => setOpen(false), []);
  const select = useCallback((rank) => setSelectedRank(rank), []);

  const persist = useCallback(
    async (patch) => {
      if (!review?.id) return;
      setSaving(true);
      setError("");
      try {
        const updated = await base44.entities.DiagnosisReview.update(review.id, patch);
        setReview((current) => ({ ...current, ...updated, differentials: current.differentials }));
      } catch (saveError) {
        setError(saveError?.message || "Could not save this review.");
      } finally {
        setSaving(false);
      }
    },
    [review],
  );

  const lock = useCallback(() => {
    const chosen = review?.differentials?.find((item) => item.rank === selectedRank);
    if (!chosen) return;
    return persist({
      status: "locked",
      selected_diagnosis: chosen.diagnosis,
      selected_rank: chosen.rank,
      locked_at: new Date().toISOString(),
    });
  }, [persist, review, selectedRank]);

  const commitHypothesis = useCallback(
    (text) => {
      const value = String(text || "").trim();
      if (!value) return;
      return persist({
        status: "locked",
        selected_diagnosis: value,
        selected_rank: null,
        locked_at: new Date().toISOString(),
      });
    },
    [persist],
  );

  const unlock = useCallback(
    () =>
      persist({
        status: "draft",
        selected_diagnosis: "",
        selected_rank: null,
        locked_at: "",
      }),
    [persist],
  );

  return {
    open,
    running,
    saving,
    error,
    review,
    selectedRank,
    start,
    close,
    select,
    lock,
    commitHypothesis,
    unlock,
  };
}
