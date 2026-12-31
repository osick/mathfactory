"use strict";
// The location is #/project/area/statement, so Back, Forward, reload and bookmarks
// work. These functions touch neither the page nor the history, so the browser and
// the Node unit tests load the same file.
const address = {
  areas: [
    "workbench",
    "work",
    "dashboard",
    "graph",
    "files",
    "history",
    "next",
    "settings",
    "help",
  ],
  // Areas whose address also names what is selected: a statement, in Files
  // a file's path, in the Workbench a stage and its item.
  selecting: ["workspace", "graph", "files", "workbench"],
  // Old places the Workbench took over (ADR 0020, W4), and the three pages
  // that left with the laboratory (ADR 0029). An address of one that is no
  // area opens this stage.
  replaced: {
    next: "results",
    agents: "experiment",
    artifacts: "results",
    reviews: "reviews",
  },
  // Any other area, including an unknown one, is the workspace: the reader.
  area(id) {
    // Discovery was renamed History; earlier addresses still arrive there.
    if (id === "discovery") return "history";
    return address.areas.includes(id) ? id : "workspace";
  },
  // A launch capability never starts with "/", so it cannot be taken for a route.
  capability(hash) {
    return hash.length > 1 && hash[1] !== "/" ? hash.slice(1) : null;
  },
  format(project, areaId, statement) {
    const parts = [project, areaId];
    if (address.selecting.includes(areaId) && statement) parts.push(statement);
    return "#/" + parts.map(encodeURIComponent).join("/");
  },
  parse(hash) {
    const m = /^#\/([^/]*)(?:\/([^/]*))?(?:\/(.*))?$/.exec(hash);
    if (!m) return null;
    try {
      return {
        project: decodeURIComponent(m[1]),
        area: m[2] || "workspace",
        statement: decodeURIComponent(m[3] || ""),
      };
    } catch {
      return null;
    }
  },
};
if (typeof module !== "undefined") module.exports = address;
