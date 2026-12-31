"""Local-only API, with an explicit project allowlist. Behind the private link
of `mathfactory open`, and only on the user's confirmed click, it runs a
MathHarness command (actions.py) or writes one shared record into
`.mathfactory/records/` (records.py). It writes nothing else to a project. An
installed Math Factory adds a project to the list only on request."""

from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import files, settings, workbench
from .graph import collect, research_graph
from .harness import HarnessAdapter, HarnessError
from .local import Library
from .work import project_work


class Opening(BaseModel):
    """A folder to open, from the Projects area of an installed Math Factory."""

    model_config = ConfigDict(extra="forbid", strict=True)
    path: str = Field(min_length=1, max_length=4096)


def recent_routes(app: FastAPI, library: Library, add) -> None:
    """Projects opened before, and opening one by its folder. Only for the
    private link of `mathfactory open`: the data routes check its token."""

    @app.get("/api/recent")
    def recent():
        return library.recent()

    @app.post("/api/open")
    def open_folder(opening: Opening):
        try:
            return {"id": add(opening.path)}
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc


class Consent(BaseModel):
    """The page asks first: a test message may cost money."""

    model_config = ConfigDict(extra="forbid", strict=True)
    send: Literal[True]


class SigningIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider: str = Field(max_length=80)
    kind: Literal["oauth", "api_key"]


class Entered(BaseModel):
    """An answer to pi's sign-in. It can be a key: it goes to pi only, and it
    is not repeated in an error."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    question: str = Field(max_length=200)
    value: str = Field(max_length=8192)


TEST_MESSAGE = (
    "This is a test from Math Factory's Settings. Reply with one word: ready."
)


def version() -> str:
    from importlib import metadata

    try:
        return metadata.version("mathfactory")
    except metadata.PackageNotFoundError:
        return "from source"


def installed_routes(app: FastAPI, library: Library, mh: str | None, locate) -> None:
    """Settings, the installation check and About (ADR 0019).
    Only for the private link of `mathfactory open`. `locate` gives a
    project's folder or raises HTTPException."""
    import platform
    import sys
    from dataclasses import asdict

    from . import doctor, local
    from .partner import pi, signin

    data = library.data

    def readable():
        try:
            return settings.overview(data)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    def readable_settings():
        try:
            return settings.load(data)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/settings")
    def show_settings():
        return readable()

    @app.post("/api/settings")
    def save_settings(chosen: settings.Settings):
        try:
            settings.save(data, chosen)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return readable()

    def agent() -> Path:
        program = settings.executable(readable_settings())
        if program is None:
            raise HTTPException(409, "pi was not found on this computer")
        return program

    def refused(call):
        try:
            return call()
        except (OSError, ValueError) as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/settings/pi/check")
    def check_pi():
        program = agent()
        return refused(
            lambda: {"program": str(program), "version": pi.versions(program)}
        )

    @app.post("/api/settings/pi/models")
    def pi_models(claude: bool | None = None):
        """What pi offers with the person's own sign-ins. Asks no model.
        `claude` tries the switch for the extension before it is saved."""
        program = agent()
        wanted = readable_settings().pi.claude if claude is None else claude
        extension = settings.bridge() if wanted else None

        def ask():
            pi.versions(program)
            return {"models": pi.models(program, extension)}

        return refused(ask)

    @app.post("/api/settings/pi/test")
    def test_pi(consent: Consent):
        """One short message to the saved model, on the person's click."""
        chosen = refused(pi.chosen)
        found = pi.answer(chosen, TEST_MESSAGE, cancelled=lambda: False, seconds=120)
        if found.state != "complete":
            reason = found.reason or f"{chosen.name} did not answer the test message"
            raise HTTPException(409, reason)
        return {"reply": found.text.strip()[:500]}

    signing = signin.SignIn()

    @app.get("/api/settings/pi/providers")
    def pi_providers():
        return refused(lambda: {"providers": signin.providers(agent())})

    @app.get("/api/settings/pi/signin")
    def signin_state():
        return signing.view()

    @app.post("/api/settings/pi/signin", status_code=202)
    def signin_start(wanted: SigningIn):
        refused(lambda: signing.start(agent(), wanted.provider, wanted.kind))
        return signing.view()

    @app.post("/api/settings/pi/signin/answer")
    def signin_answer(given: Entered):
        refused(lambda: signing.answer(given.question, given.value))
        return signing.view()

    @app.post("/api/settings/pi/signin/cancel")
    def signin_cancel():
        signing.cancel()
        return signing.view()

    # The first page says once what is missing (ADR 0027). It is remembered in
    # an empty file, so that the settings stay those the person made.
    greeted = data / "setup-seen"

    @app.get("/api/setup")
    def setup():
        return {"seen": greeted.is_file()}

    @app.post("/api/setup")
    def setup_seen():
        data.mkdir(parents=True, exist_ok=True, mode=0o700)
        greeted.touch(mode=0o600)
        return {"seen": True}

    @app.get("/api/doctor")
    def installation(
        project: str | None = Query(default=None, max_length=64),
        fresh: bool = False,
    ):
        folder = locate(project) if project else None
        if fresh:
            # Something was just set up: look again, and do not remember.
            pi.forget()
        found = doctor.examine(folder, Path(mh) if mh else None)
        return {
            "platform": local.platform_name(),
            "data": str(data),
            "checks": [asdict(c) for c in found],
            "summary": doctor.summary(found),
        }

    @app.get("/api/about")
    def about():
        return {
            "mathfactory": version(),
            "mathharness": doctor.version([mh, "--version"]) if mh else None,
            "python": sys.version.split()[0],
            "platform": local.platform_name() + " · " + platform.machine(),
        }


def file_routes(app: FastAPI, locate) -> None:
    """The project's own files, read-only (ADR 0018). `locate` gives a
    project's folder or raises HTTPException."""

    @app.get("/api/projects/{project_id}/files")
    def project_files(project_id: str):
        return files.listing(locate(project_id))

    @app.get("/api/projects/{project_id}/commits")
    def project_commits(project_id: str):
        return files.commits(locate(project_id))

    @app.get("/api/projects/{project_id}/file")
    def project_file(project_id: str, path: str = Query(max_length=4096)):
        try:
            return files.read(locate(project_id), path)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc


def create_app(
    projects: Mapping[str, Path],
    adapter: HarnessAdapter | None = None,
    *,
    token: str | None = None,
    host: str | None = None,
    library: Library | None = None,
) -> FastAPI:
    """With a token, the data is served only to a page opened from the private
    link, on the expected address. Without one, as in development, to any page
    on the loopback address."""
    if (token is None) != (host is None):
        raise ValueError("A private link needs both its token and its address")
    allowed = {}
    for key, path in projects.items():
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", key):
            raise ValueError(f"Invalid project ID: {key}")
        resolved = Path(path).resolve(strict=True)
        if not resolved.is_dir() or not (resolved / "mh.toml").is_file():
            raise ValueError(f"Not a MathHarness project: {key}")
        allowed[key] = resolved
    harness = adapter or HarnessAdapter()
    # No generated API pages: they would answer without the private link and
    # load their scripts from another site.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    assets = Path(__file__).parent / "static"

    if token is not None:

        @app.middleware("http")
        async def guard(request: Request, call_next):
            # The address check also stops pages that rebind a name to 127.0.0.1.
            h = request.headers
            origin = "http://" + str(host)
            if h.get("host") != host or h.get("origin", origin) != origin:
                return JSONResponse({"detail": "Invalid origin"}, 403)
            if request.url.path.startswith("/api/") and not secrets.compare_digest(
                h.get("authorization", "").encode(), ("Bearer " + token).encode()
            ):
                return JSONResponse(
                    {"detail": "Open the current private launch link"}, 401
                )
            response = await call_next(request)
            response.headers.update(
                {
                    "cache-control": "no-store",
                    "referrer-policy": "no-referrer",
                    "x-frame-options": "DENY",
                    "x-content-type-options": "nosniff",
                }
            )
            return response

    app.mount("/static", StaticFiles(directory=assets), name="static")

    def locate(project_id: str) -> Path:
        if project_id not in allowed:
            raise HTTPException(404, "Unknown project")
        return allowed[project_id]

    if library is not None:

        def add(path: str) -> str:
            key = library.add(path)
            allowed[key] = library.paths[key]
            return key

        recent_routes(app, library, add)
        installed_routes(app, library, harness.executable, locate)
        if token is not None:
            # The Workbench's actions: MathHarness commands on the user's
            # click, only behind the private link (ADR 0020, step W5a).
            from .actions import action_routes
            from .commits import commit_routes
            from .projects import project_routes
            from .records import record_routes

            def current(project_id: str):
                try:
                    return harness.snapshot(locate(project_id))
                except HarnessError as exc:
                    raise HTTPException(502, str(exc)) from exc

            actions = action_routes(app, locate, current, lambda _: harness.executable)
            # Reviews and publications, written as shared records (step W5b).
            record_routes(app, locate, current, actions.alone)
            # A commit with the files the person ticks (ADR 0024).
            commit_routes(app, locate, lambda _: harness.executable, actions.alone)
            project_routes(
                app, library, add, harness.executable, locate, current, actions.alone
            )

    @app.get("/", include_in_schema=False)
    def index():
        if token is None:
            return FileResponse(assets / "index.html")
        # Behind its private link the server runs MathHarness commands on a
        # click (W5a), so the page no longer says "Read only".
        page = (assets / "index.html").read_text()
        return HTMLResponse(page.replace("Local · Read only", "Local"))

    @app.get("/api/projects")
    def list_projects():
        return [{"id": key} for key in sorted(allowed)]

    @app.get("/api/projects/{project_id}/snapshot")
    def snapshot(project_id: str):
        project = locate(project_id)
        try:
            return harness.snapshot(project)
        except HarnessError as exc:
            raise HTTPException(502, str(exc)) from exc

    @app.get("/api/projects/{project_id}/next")
    def next_steps(project_id: str):
        project = locate(project_id)
        try:
            return harness.next_steps(project)
        except HarnessError as exc:
            raise HTTPException(502, str(exc)) from exc

    @app.get("/api/projects/{project_id}/work")
    def work_list(project_id: str):
        return project_work(project_id, snapshot(project_id))

    def sources(project_id: str):
        return collect.live(project_id, snapshot(project_id), folder=locate(project_id))

    @app.get("/api/projects/{project_id}/graph")
    def graph(project_id: str):
        """The research graph with derived state. A projection, rebuilt per request."""
        return research_graph(sources(project_id)).model_dump(mode="json")

    @app.get("/api/projects/{project_id}/workbench")
    def workbench_view(project_id: str):
        """The seven stages of the project (ADR 0020). Read-only, rebuilt per request."""
        return workbench.view(sources(project_id)).model_dump(mode="json")

    file_routes(app, locate)
    return app
