import { useCallback, useEffect, useState } from "react";
import { clinicalApi } from "@/lib/clinicalApi";

// Patients and session notes come from the backend. Documents and the question history are
// not connected yet, so they stay empty rather than showing old browser-stored records.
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
      const patient = await clinicalApi.getPatient(patientId).catch((error) => {
        if (error?.status === 404) return null;
        throw error;
      });
      if (!patient) {
        setState({ ...EMPTY, loading: false, notFound: true });
        return;
      }
      const notes = await clinicalApi.listNotes(patientId);
      setState({ ...EMPTY, loading: false, patient, notes });
    } catch (error) {
      setState((current) => ({ ...current, loading: false, error }));
    }
  }, [patientId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { ...state, refresh };
}
