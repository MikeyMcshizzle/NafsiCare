import { useCallback, useEffect, useState } from "react";
import { base44 } from "@/api/base44Client";

const EMPTY = {
  loading: true,
  patient: null,
  documents: [],
  notes: [],
  queries: [],
  notFound: false,
  error: null,
};

export default function usePatientChart(patientId) {
  const [state, setState] = useState(EMPTY);

  const refresh = useCallback(async () => {
    try {
      const patient = await base44.entities.Patient.get(patientId).catch((error) => {
        if (error?.status === 404) return null;
        throw error;
      });

      if (!patient) {
        setState({ ...EMPTY, loading: false, notFound: true });
        return;
      }

      const [documents, notes, queries] = await Promise.all([
        base44.entities.Document.filter({ patient_id: patientId }, { sort: "-created_date", limit: 100 }),
        base44.entities.SessionNote.filter({ patient_id: patientId }, { sort: "-session_date", limit: 100 }),
        base44.entities.QueryLog.filter({ patient_id: patientId }, { sort: "-timestamp", limit: 25 }),
      ]);

      setState({
        loading: false,
        patient,
        documents: documents?.items ?? [],
        notes: notes?.items ?? [],
        queries: queries?.items ?? [],
        notFound: false,
        error: null,
      });
    } catch (error) {
      setState((current) => ({ ...current, loading: false, error }));
    }
  }, [patientId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { ...state, refresh };
}