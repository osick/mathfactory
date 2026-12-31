"use strict";
// The text comes from the main process in the address; it is set as text,
// never as markup.
const query = new URLSearchParams(location.search);
document.getElementById("title").textContent =
  query.get("title") || "Math Factory did not start";
document.getElementById("detail").textContent = query.get("detail") || "";
const report = query.get("doctor");
if (report) {
  document.getElementById("doctor").textContent = report;
  document.getElementById("report").hidden = false;
}
document.getElementById("retry").onclick = () =>
  window.mathfactoryDesktop?.retry();
