"use strict";
// The Math Factory window (ADR 0015, step 2). A thin shell: it starts
// `mathfactory open` and shows the page it serves. Everything else, including
// what may be read and written, stays with that server and its private link.

const {
  app,
  BrowserWindow,
  Menu,
  dialog,
  ipcMain,
  session,
  shell,
} = require("electron");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const server = require("./server");
const runtime = require("./runtime");
const sandbox = require("./sandbox");

let current = null; // { child, link, origin, token }
let win = null;
let quitting = false;
// What `mathfactory open` handed over: folders, Partner, MathHarness.
const handed = server.given(process.argv);

// The pi in the package; from a checkout, what `node bring-pi.js` put there.
const resources = app.isPackaged ? process.resourcesPath : __dirname;
const env = server.pi(resources);
// Python, Math Factory and MathHarness from the package (ADR 0027): where they
// run from, and the folder that stays where it is. MF_RUNTIME names another
// folder like the package's, for the tests.
let mine = null; // { folder, lasting }

function prepare() {
  if (mine) return;
  const folder = runtime.own(process.env.MF_RUNTIME || resources);
  if (folder)
    mine = process.env.APPIMAGE
      ? runtime.settle(folder, runtime.dataHome())
      : { folder, lasting: folder };
  Object.assign(env, server.around(mine?.folder));
}

const settingsFile = () => path.join(app.getPath("userData"), "settings.json");
function settings() {
  try {
    return { partner: true, ...JSON.parse(fs.readFileSync(settingsFile())) };
  } catch {
    return { partner: true };
  }
}
function save(values) {
  fs.mkdirSync(path.dirname(settingsFile()), { recursive: true, mode: 0o700 });
  fs.writeFileSync(settingsFile(), JSON.stringify(values, null, 2), {
    mode: 0o600,
  });
}

// Something is missing or broke: say what in the window, with what
// `mathfactory doctor` reports, and offer to try again. The window stays.
async function problem(title, detail, file) {
  if (!win) return;
  const report = await server.doctor(file, { env });
  win.loadFile(path.join(__dirname, "problem.html"), {
    query: { title, detail, ...(report ? { doctor: report } : {}) },
  });
}

// MF_DESKTOP_TRACE=1 writes the steps of the start to the error output.
const trace = (...words) => {
  if (process.env.MF_DESKTOP_TRACE) console.error("[window]", ...words);
};

async function launch() {
  try {
    prepare();
  } catch (e) {
    return problem("Math Factory could not be put in place", e.message, null);
  }
  const file = server.command(undefined, undefined, mine?.folder);
  trace("command", file);
  if (!file)
    return problem(
      "Math Factory is not installed",
      "The command `mathfactory` was not found on this computer. Install it " +
        "as the install guide says (uv tool install), then try again.",
      null,
    );
  try {
    current = await server.start(
      file,
      server.args({
        ...settings(),
        ...(handed.partner ? { partner: true } : {}),
        mh: handed.mh,
      }),
      { env },
    );
  } catch (e) {
    current = null;
    trace("did not start:", e.message);
    return problem("Math Factory did not start", e.message, file);
  }
  trace("serving at", current.origin);
  current.child.on("exit", () => {
    if (quitting) return;
    current = null;
    problem("Math Factory stopped", "The local server stopped.", file);
  });
  // The page keeps the link's capability when its script first runs: the
  // folders are opened only after that, or the next load would come without it.
  try {
    await win.loadURL(current.link);
    trace("page loaded");
  } catch (e) {
    trace("page did not load:", e.message);
    // A load that failed shows Chromium's error; there is no project to open.
    return;
  }
  // Each folder through the server, as Open Project Folder does; the last
  // one is shown. A folder that cannot be opened says why and the start
  // page stays.
  for (const folder of handed.folders) await openFolder(folder);
}

// Open a project by its folder through the server, then show it.
async function openFolder(folder) {
  if (!current || typeof folder !== "string" || !path.isAbsolute(folder))
    return;
  try {
    const r = await fetch(current.origin + "/api/open", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + current.token,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ path: folder }),
    });
    const value = await r.json().catch(() => ({}));
    if (!r.ok)
      throw new Error(value.detail || "Request failed (" + r.status + ")");
    const target =
      current.origin + "/#/" + encodeURIComponent(value.id) + "/workbench";
    // On the page already open only the fragment would change, and the page
    // would not learn of the project it has not listed: load it afresh.
    const same =
      win.webContents.getURL().split("#")[0] === current.origin + "/";
    await win.loadURL(target).catch(() => {});
    if (same) win.webContents.reload();
  } catch (e) {
    console.error("This folder cannot be opened:", folder, e.message);
    dialog.showMessageBox(win, {
      type: "warning",
      message: "This folder cannot be opened",
      detail: e.message,
    });
  }
}

// Open a file of a project in the editor. The page names the project and the
// path; only a file the server lists for that project is opened.
async function openInEditor(request) {
  const project = request?.project;
  if (
    !current ||
    typeof project !== "string" ||
    !/^[A-Za-z0-9][\w-]{0,63}$/.test(project)
  )
    return;
  try {
    const r = await fetch(
      current.origin + "/api/projects/" + project + "/files",
      { headers: { Authorization: "Bearer " + current.token } },
    );
    if (!r.ok) throw new Error("Request failed (" + r.status + ")");
    const listing = await r.json();
    // The editor chosen in Settings; without an answer, VS Code if installed.
    const chosen = await fetch(current.origin + "/api/settings", {
      headers: { Authorization: "Bearer " + current.token },
    })
      .then((answer) => (answer.ok ? answer.json() : null))
      .catch(() => null);
    const target = server.editorTarget(
      listing,
      request.path,
      server.editorFor(chosen?.settings?.editor),
    );
    if (!target) return;
    if (target.reveal) return shell.showItemInFolder(target.reveal);
    spawn(target.command, target.args, {
      detached: true,
      stdio: "ignore",
      env: { ...process.env, PATH: server.searchPath() },
    }).unref();
  } catch (e) {
    dialog.showMessageBox(win, {
      type: "warning",
      message: "The editor could not be started",
      detail: e.message,
    });
  }
}

function showArea(id) {
  win?.webContents.send("show-area", id);
}

async function chooseFolder() {
  const result = await dialog.showOpenDialog(win, {
    title: "Open a MathHarness project",
    properties: ["openDirectory"],
  });
  if (!result.canceled && result.filePaths[0]) openFolder(result.filePaths[0]);
}

// The path of a folder or a file the person chooses, for a form of the page.
async function choose(what) {
  const result = await dialog.showOpenDialog(win, {
    title: what === "folder" ? "Choose a folder" : "Choose a file",
    properties:
      what === "folder" ? ["openDirectory", "createDirectory"] : ["openFile"],
  });
  return result.canceled ? null : (result.filePaths[0] ?? null);
}

async function restart() {
  quitting = true;
  await server.stop(current?.child);
  quitting = false;
  current = null;
  win.loadURL("about:blank");
  launch();
}

function menu() {
  const partner = settings().partner;
  const mac = process.platform === "darwin";
  return Menu.buildFromTemplate([
    ...(mac ? [{ role: "appMenu" }] : []),
    {
      label: "File",
      submenu: [
        {
          label: "Open Project Folder…",
          accelerator: "CmdOrCtrl+O",
          click: chooseFolder,
        },
        {
          label: "Settings…",
          accelerator: "CmdOrCtrl+,",
          click: () => showArea("settings"),
        },
        { type: "separator" },
        {
          label: "Research Partner (projects must be in Git)",
          type: "checkbox",
          checked: partner,
          click: (item) => {
            save({ ...settings(), partner: item.checked });
            restart();
          },
        },
        { type: "separator" },
        mac ? { role: "close" } : { role: "quit" },
      ],
    },
    { role: "editMenu" },
    {
      label: "View",
      submenu: [
        {
          label: "Workbench",
          accelerator: "CmdOrCtrl+1",
          click: () => showArea("workbench"),
        },
        {
          label: "Graph",
          accelerator: "CmdOrCtrl+2",
          click: () => showArea("graph"),
        },
        {
          label: "Files",
          accelerator: "CmdOrCtrl+3",
          click: () => showArea("files"),
        },
        {
          label: "History",
          accelerator: "CmdOrCtrl+4",
          click: () => showArea("history"),
        },
        { type: "separator" },
        { role: "reload" },
        { type: "separator" },
        { role: "resetZoom" },
        { role: "zoomIn" },
        { role: "zoomOut" },
        { type: "separator" },
        { role: "togglefullscreen" },
      ],
    },
    { role: "windowMenu" },
    {
      role: "help",
      submenu: [
        {
          label: "Math Factory Help",
          accelerator: "F1",
          click: () => showArea("help"),
        },
        { label: "About Math Factory", click: () => showArea("help") },
      ],
    },
  ]);
}

function createWindow() {
  win = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 760,
    minHeight: 520,
    title: "Math Factory",
    // Linux takes the icon from the window; macOS from the bundle.
    icon: path.join(__dirname, "build", "icon.png"),
    backgroundColor: "#141414",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      sandbox: true,
      nodeIntegration: false,
      spellcheck: false,
    },
  });
  // The window shows only the local server. Web links open in the browser.
  const local = (url) =>
    current && (url === current.link || url.startsWith(current.origin + "/"));
  win.webContents.on("will-navigate", (event, url) => {
    if (!local(url) && url !== "about:blank") {
      event.preventDefault();
      if (/^https:\/\//.test(url)) shell.openExternal(url);
    }
  });
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  win.on("closed", () => {
    win = null;
  });
}

// Tests and side-by-side installations keep their settings apart.
if (process.env.MF_DESKTOP_DATA)
  app.setPath("userData", process.env.MF_DESKTOP_DATA);

if (!app.requestSingleInstanceLock()) {
  // One window: a second start brings the first one forward.
  app.quit();
} else {
  app.on("second-instance", (_, argv) => {
    // `mathfactory open` again: its folders open in this window.
    for (const folder of server.given(argv).folders) openFolder(folder);
    if (win) {
      if (win.isMinimized()) win.restore();
      win.focus();
    }
  });
  app.whenReady().then(() => {
    // The page needs no camera, microphone, location or notifications.
    session.defaultSession.setPermissionRequestHandler((_, __, allow) =>
      allow(false),
    );
    ipcMain.on("open-folder", (event, folder) => {
      if (win && event.sender === win.webContents) openFolder(folder);
    });
    ipcMain.on("open-in-editor", (event, request) => {
      if (win && event.sender === win.webContents) openInEditor(request);
    });
    ipcMain.handle("choose", (event, what) =>
      win && current && event.sender === win.webContents ? choose(what) : null,
    );
    // For the first page and Settings: what this computer lacks, and the two
    // things the window can do about it. Each takes nothing from the page.
    const answer = (name, what) =>
      ipcMain.handle(name, (event) =>
        win && current && event.sender === win.webContents ? what() : null,
      );
    answer("terminal", () => mine && runtime.terminal(mine.lasting));
    answer("for-terminal", () => mine && runtime.forTerminal(mine.lasting));
    answer("sandbox-plan", () => sandbox.plan());
    let settingUp = null;
    answer("sandbox-set-up", () => {
      settingUp ??= sandbox.setUp().finally(() => (settingUp = null));
      return settingUp;
    });
    ipcMain.on("retry", (event) => {
      if (win && event.sender === win.webContents && !current) restart();
    });
    Menu.setApplicationMenu(menu());
    createWindow();
    launch();
  });
  app.on("window-all-closed", () => app.quit());
  app.on("before-quit", (event) => {
    if (!current?.child || current.child.exitCode !== null) return;
    // Let the server close its records before the app ends.
    event.preventDefault();
    quitting = true;
    const child = current.child;
    current = null;
    server.stop(child).then(() => app.quit());
  });
}
