// Minor frontend deterrent only. Real access controls remain in Flask.
document.addEventListener("contextmenu", (event) => {
  event.preventDefault();
});

document.addEventListener("keydown", (event) => {
  const key = event.key.toLowerCase();
  const modified = event.ctrlKey || event.metaKey;

  const f12 = event.key === "F12";
  const viewSource = modified && !event.altKey && key === "u";
  const devTools =
    modified &&
    event.shiftKey &&
    (key === "i" || key === "j");

  if (f12 || viewSource || devTools) {
    event.preventDefault();
  }
});