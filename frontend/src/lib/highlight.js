export function flashElement(element) {
  if (!element || typeof element.classList === "undefined") return;
  element.classList.remove("evidence-flash");
  // force a reflow so the animation restarts on repeat clicks
  void element.offsetWidth;
  element.classList.add("evidence-flash");
  window.setTimeout(() => element.classList.remove("evidence-flash"), 2600);
}

/** Smooth-scroll to a telemetry node card in the chart and highlight it briefly. */
export function focusNode(nodeId) {
  const element = document.getElementById(nodeId);
  if (!element) return false;
  element.scrollIntoView({ behavior: "smooth", block: "center" });
  flashElement(element);
  return true;
}

/** Smooth-scroll to a note card in the chart and highlight it briefly. */
export function focusNote(noteId) {
  const element = document.getElementById(`note-${noteId}`);
  if (!element) return false;
  element.scrollIntoView({ behavior: "smooth", block: "center" });
  flashElement(element);
  return true;
}