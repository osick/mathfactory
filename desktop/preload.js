"use strict";
// What the window adds to the page, and nothing else:
// - dropping a project folder opens it, as the Projects area does;
// - the system's dialog to choose a folder or a file for a form;
// - "Open in editor" in the Files area, for a file the server lists;
// - the View menu switches between areas, and the menu opens Settings and
//   Help.
// Only these messages reach the main process, which checks each one.

const { contextBridge, ipcRenderer, webUtils } = require("electron");

window.addEventListener("dragover", (event) => {
  if (event.dataTransfer?.types.includes("Files")) event.preventDefault();
});
window.addEventListener("drop", (event) => {
  const files = event.dataTransfer?.files;
  if (!files?.length) return;
  event.preventDefault();
  const folder = webUtils.getPathForFile(files[0]);
  if (folder) ipcRenderer.send("open-folder", folder);
});

contextBridge.exposeInMainWorld("mathfactoryDesktop", {
  // On the page that says what is missing: start again.
  retry: () => ipcRenderer.send("retry"),
  openInEditor: (project, path) =>
    ipcRenderer.send("open-in-editor", {
      project: String(project),
      path: String(path),
    }),
  // The system's own dialog for a folder or a file: its path, or null. The
  // page writes it into a field, where the person sees it.
  choose: (what) =>
    ipcRenderer.invoke("choose", what === "folder" ? "folder" : "file"),
  // The first page and Settings: `mh` for the terminal, and what the sandbox
  // needs from the system. Setting up asks for the administrator's password.
  terminal: () => ipcRenderer.invoke("terminal"),
  forTerminal: () => ipcRenderer.invoke("for-terminal"),
  sandboxPlan: () => ipcRenderer.invoke("sandbox-plan"),
  setUpSandbox: () => ipcRenderer.invoke("sandbox-set-up"),
});

const AREAS = new Set([
  "workbench",
  "graph",
  "files",
  "history",
  "settings",
  "help",
]);
ipcRenderer.on("show-area", (_, id) => {
  if (AREAS.has(id)) document.getElementById(id)?.click();
});
