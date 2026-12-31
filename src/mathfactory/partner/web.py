"""Authenticated, local-only conversation API separate from the read-only app."""

import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import work, workbench
from ..actions import action_routes
from ..api import file_routes, installed_routes, recent_routes
from ..commits import commit_routes
from ..graph import collect, research_graph
from ..harness import HarnessError
from ..projects import project_routes
from ..records import record_routes
from . import pi
from .chat import Turn
from .orders import Orders, order_routes


def create_chat_app(
    session, token, host, *, scopes, library=None, opener=None, mh=None
):
    """The projects of `scopes`, as `mathfactory open --partner` serves them,
    and those opened later by their folder. `session` holds the lock under
    which one reply runs at a time."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    assets = Path(__file__).parents[1] / "static"
    app.mount("/static", StaticFiles(directory=assets), name="static")

    signing_key = secrets.token_bytes(32)
    working: dict = {}
    projects = dict(scopes)

    def resolve(project):
        key = session.project if project is None else project
        if key not in projects:
            raise HTTPException(404, "Unknown project")
        return projects[key]

    def live(project):
        with session.lock:
            return resolve(project).read_snapshot()

    def place(project):
        return resolve(project).path

    def add(path):
        with session.lock:
            key, scope = opener(path)
            projects[key] = scope
            return key

    installed = library is not None and opener is not None
    if installed:
        recent_routes(app, library, add)
        installed_routes(app, library, mh, place)
    # The Workbench's actions (ADR 0020, step W5a).
    actions = action_routes(app, place, live, lambda project: str(resolve(project).mh))
    # Reviews and publications, written as shared records (step W5b). The
    # Partner itself has no tool that reaches these routes.
    record_routes(app, place, live, actions.alone)
    # A commit with the files the person ticks (ADR 0024).
    commit_routes(app, place, lambda project: str(resolve(project).mh), actions.alone)
    if installed:
        project_routes(app, library, add, str(mh), place, live, actions.alone)

    # Orders to the Partner that works in a copy (ADR 0022).
    def work_of(project):
        with session.lock:
            scope = resolve(project)
            if project not in working:
                working[project] = Orders(scope)
            return working[project]

    order_routes(app, work_of, actions.alone)

    @app.exception_handler(HarnessError)
    async def unavailable(request, exc):
        return JSONResponse({"detail": "Could not read the MathHarness snapshot"}, 502)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        h = request.headers
        if (
            h.get("host") != host
            or h.get("origin", "http://" + host) != "http://" + host
        ):
            return JSONResponse({"detail": "Invalid origin"}, 403)
        if request.url.path.startswith(
            ("/chat/", "/api/")
        ) and not secrets.compare_digest(
            h.get("authorization", "").encode(), ("Bearer " + token).encode()
        ):
            return JSONResponse({"detail": "Open the current private launch link"}, 401)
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

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, 409)

    @app.get("/")
    def home():
        # Compose the live page from the same navigation, reader and inspector
        # as the read-only cockpit. Only the authenticated app supplies chat.
        shell = (assets / "index.html").read_text()
        dock = (assets / "partner/dock.html").read_text()
        return HTMLResponse(
            shell.replace(
                "</head>",
                '<link rel="stylesheet" href="/static/partner/partner.css"><script defer src="/static/partner/orders.js"></script><script defer src="/static/partner/partner.js"></script></head>',
            )
            .replace("Local · Read only", "Local · Partner")
            .replace("</body>", dock + "</body>")
        )

    @app.get("/api/projects")
    def list_projects():
        return [{"id": key} for key in projects]

    @app.get("/api/projects/{project}/snapshot")
    def snapshot(project: str):
        return live(project)

    def sources(project: str):
        return collect.live(project, snapshot(project), folder=place(project))

    @app.get("/api/projects/{project}/graph")
    def graph(project: str):
        """The research graph with derived state. Read-only, rebuilt per request."""
        return research_graph(sources(project)).model_dump(mode="json")

    @app.get("/api/projects/{project}/workbench")
    def workbench_view(project: str):
        """The seven stages of the project (ADR 0020). Read-only, rebuilt per request."""
        return workbench.view(sources(project)).model_dump(mode="json")

    file_routes(app, place)

    @app.get("/api/projects/{project}/work")
    def work_list(project: str):
        return work.personal_work(resolve(project))

    @app.post("/api/projects/{project}/work")
    def decide(project: str, decision: work.Decision):
        return work.personal_work(resolve(project), decision)

    @app.get("/chat/turns")
    def turns(project: str | None = None):
        scope = resolve(project)
        return work_of(scope.project).rows(scope.turns(with_context=True))

    @app.post("/chat/preview")
    def preview(turn: Turn, project: str | None = None):
        scope = resolve(project)
        prompt, _, sources, _ = scope.preview(turn)
        try:
            consent = scope.confirmation(turn, prompt, signing_key)
        except pi.PiError:
            # The text can be read before a model is chosen, but not sent.
            consent = None
        return {
            "prompt": prompt,
            "system": pi.ANSWERING,
            "sources": sources,
            "consent": consent,
        }

    @app.get("/chat/model")
    def model():
        """The model that answers, or what is missing. Nothing is asked."""
        try:
            return {"model": pi.chosen().name, "missing": ""}
        except pi.PiError as exc:
            return {"model": "", "missing": str(exc)}

    @app.post("/chat/turns", status_code=202)
    def submit(turn: Turn, project: str | None = None):
        resolve(project).submit(turn, signing_key)
        return {"id": turn.id}

    @app.post("/chat/{key}/cancel")
    def cancel(key: str, project: str | None = None):
        resolve(project).cancel(key)
        return {"id": key}

    @app.post("/chat/{key}/save")
    def save(key: str, project: str | None = None):
        resolve(project).save(key)
        return {"id": key}

    return app
