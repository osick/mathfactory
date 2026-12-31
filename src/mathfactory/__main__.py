"""Math Factory on this computer.

    mathfactory open [REPOSITORY ...]   read a MathHarness project in the window;
                                        without one, choose among those opened before
    mathfactory open --partner [...]    with the Research Partner and Work
    mathfactory open --browser [...]    in a browser instead (as always on WSL2)
    mathfactory doctor [REPOSITORY]     show what is installed and what is missing

For development, `mathfactory dev --project ID=PATH` serves named projects
without a private link.
"""

from __future__ import annotations

import argparse
import os
import secrets
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import doctor, local, window
from .api import create_app
from .harness import HarnessAdapter, HarnessError


def serve(argv: list[str]) -> None:
    """The development form: named projects on a fixed port, no private link."""
    parser = argparse.ArgumentParser(
        prog="mathfactory dev",
        description="Development: serve named projects read-only on a fixed "
        "port, without a private link. To read a project, use `mathfactory open`.",
    )
    parser.add_argument(
        "--project",
        action="append",
        required=True,
        metavar="ID=PATH",
        help="Allow a trusted local MathHarness project; repeat for multiple projects",
    )
    parser.add_argument(
        "--mh", default="mh", help="Path to trusted MathHarness executable"
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    projects = {}
    for item in args.project:
        key, sep, path = item.partition("=")
        if not sep or not key or not path or key in projects:
            parser.error("--project requires a unique ID=PATH")
        projects[key] = Path(path)
    app = create_app(projects, HarnessAdapter(args.mh))
    # Without a private link, at least only under this computer's own names: a
    # web page that points its own name at 127.0.0.1 is refused.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    uvicorn.run(app, host="127.0.0.1", port=args.port)


def bind(port: int, fixed: bool) -> socket.socket:
    """A listening place on the loopback address. The next free port when the
    usual one is taken, unless the reader asked for that port."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # As uvicorn does: a port just released by a stopped server is free again.
    if sys.platform != "win32":
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        if fixed:
            sock.close()
            raise OSError(f"Port {port} is in use. Choose another with --port.")
        sock.bind(("127.0.0.1", 0))
    # Listening before the link is printed: a client that follows it at once,
    # such as the desktop window, is not refused. Requests wait until the
    # server runs.
    sock.listen(128)
    return sock


def browse(server: uvicorn.Server, page: Path) -> None:
    """Opens the forwarding page once the server answers."""
    for _ in range(200):
        if server.started:
            webbrowser.open(page.as_uri())
            return
        if server.should_exit:
            return
        time.sleep(0.05)


def open_window(args) -> int:
    """Hand the folders to the window, which serves them itself. No silent
    switch to the browser: without a window, say what to do."""
    mh = local.find_mh(args.mh)
    if mh is None:
        raise ValueError(
            "MathHarness (mh) was not found. Run `mathfactory doctor` to see what is missing."
        )
    command = window.locate()
    if command is None:
        print(f"mathfactory: {window.MISSING}", file=sys.stderr)
        return 1
    if args.repository:
        folders = [Path(r).expanduser().resolve() for r in args.repository]
    elif (Path.cwd() / "mh.toml").is_file():
        folders = [Path.cwd()]
    else:
        folders = []
    for folder in folders:
        if not folder.is_dir():
            raise ValueError(f"No such folder: {folder}")
    window.start(command, window.arguments(folders, args.partner, mh))
    print("Math Factory opens in its window.", flush=True)
    return 0


def open_projects(args) -> int:
    mh = local.find_mh(args.mh)
    if mh is None:
        raise ValueError(
            "MathHarness (mh) was not found. Run `mathfactory doctor` to see what is missing."
        )
    library = local.Library(local.data_home())
    # pi with the model chosen in Settings (ADR 0025), also for the reviews and
    # the test message of a start without the Partner.
    from . import settings
    from .partner import pi

    pi.configured = settings.resolver(library.data)
    # Without a folder named: this one if it is a project, else none, and the
    # page offers the projects opened before.
    if args.repository:
        repositories = list(args.repository)
    elif (Path.cwd() / "mh.toml").is_file():
        repositories = [Path.cwd()]
    else:
        repositories = []
    session = None
    scopes: dict = {}
    try:
        if args.partner:
            session, opener = partner_session(args, library, mh, scopes)
            for repository in repositories:
                opener(repository)
        else:
            opener = None
            for repository in repositories:
                library.add(repository)
        return serve_link(args, library, mh, session, scopes, opener)
    finally:
        # Stop a running reply before the records it writes to are closed.
        if session is not None:
            session.close()
        for scope in reversed(list(scopes.values())):
            scope.close()


def partner_session(args, library, mh, scopes):
    """Projects with the Partner: each its records in its data folder, one
    reply at a time across all of them. Returns the session and a function
    that opens a project by its folder."""
    from .partner.repository import Repository, Session, version

    os.umask(0o077)
    session = Session()

    def opener(path):
        folder = Path(path).expanduser().resolve()
        if not folder.is_dir():
            raise ValueError(f"No such folder: {folder}")
        local.settings(folder)
        # A Git repository with a commit, checked before it is recorded.
        version(folder)
        key = library.add(folder)
        if key not in scopes:
            try:
                scopes[key] = Repository(
                    folder, library.place(key), key, mh, controller=session
                )
            except BlockingIOError:
                library.paths.pop(key)
                raise ValueError(
                    f"Another Math Factory Partner has this project open: {folder}"
                ) from None
            except HarnessError as exc:
                library.paths.pop(key)
                raise ValueError(f"MathHarness cannot read {folder}: {exc}") from exc
        return key, scopes[key]

    return session, opener


def serve_link(args, library, mh, session, scopes, opener) -> int:
    sock = bind(args.port or 8765, args.port is not None)
    port = sock.getsockname()[1]
    host = f"127.0.0.1:{port}"
    token = secrets.token_urlsafe(32)
    if session is not None:
        from .partner.web import create_chat_app

        app = create_chat_app(
            session,
            token,
            host,
            scopes=dict(scopes),
            library=library,
            opener=opener,
            mh=str(mh),
        )
    else:
        app = create_app(
            dict(library.paths),
            HarnessAdapter(str(mh)),
            token=token,
            host=host,
            library=library,
        )
    link = f"http://{host}/#{token}"
    server = uvicorn.Server(
        uvicorn.Config(app, access_log=False, proxy_headers=False, log_level="warning")
    )
    print("Math Factory" + (" · Partner" if session else ""), flush=True)
    for key, repository in library.paths.items():
        print(f"  {key}: {repository}", flush=True)
    if not library.paths:
        print("  No project in this folder. Choose one in the browser.", flush=True)
    print("Private local link (keep this terminal open, Ctrl+C stops):", flush=True)
    print(link, flush=True)
    page = None
    if not args.no_browser and not local.wsl():
        page = local.launch_page(library.data, link)
        threading.Thread(target=browse, args=(server, page), daemon=True).start()
    elif local.wsl():
        print("Open the link in a browser on Windows.", flush=True)
    try:
        server.run(sockets=[sock])
    finally:
        sock.close()
        if page:
            page.unlink(missing_ok=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["dev"]:
        serve(argv[1:])
        return 0
    parser = argparse.ArgumentParser(
        prog="mathfactory",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", metavar="{open,doctor}")
    opening = commands.add_parser(
        "open", help="Read one or more MathHarness projects in the window"
    )
    opening.add_argument(
        "repository",
        nargs="*",
        help="Project folders (default: this folder if it is a project; "
        "otherwise choose in the browser)",
    )
    opening.add_argument("--mh", help="The MathHarness executable to trust")
    opening.add_argument(
        "--port",
        type=int,
        help="With --browser or --no-browser. Default: 8765, else a free port",
    )
    shown = opening.add_mutually_exclusive_group()
    shown.add_argument(
        "--browser",
        action="store_true",
        help="Open in the default browser instead of the window",
    )
    shown.add_argument(
        "--no-browser",
        action="store_true",
        help="Only serve and print the private link (the window uses this)",
    )
    opening.add_argument(
        "--partner",
        action="store_true",
        help="Add the Research Partner and Work (needs a Git repository)",
    )
    checking = commands.add_parser(
        "doctor", help="Show what is installed and what is missing"
    )
    checking.add_argument("repository", nargs="?", help="Also check this project")
    checking.add_argument("--mh", help="The MathHarness executable to check")
    checking.add_argument("--json", action="store_true", help="Machine-readable")
    if not argv:
        parser.print_help()
        return 0
    if argv[0].startswith("--project"):
        parser.error("serving named projects is `mathfactory dev --project ID=PATH`")
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    # The window says where its pi is. Without it, the pi of the same package.
    if not {"MF_WINDOW_PI", "MF_WINDOW_NODE"} & set(os.environ):
        os.environ.update(window.beside())
    if args.command == "doctor":
        return doctor.main(args)
    if args.port is not None and not 1024 <= args.port <= 65535:
        parser.error("Choose a port from 1024 to 65535")
    # On WSL2 the browser of Windows takes the window's place, Partner included.
    if local.wsl() and not (args.browser or args.no_browser):
        args.browser = args.partner = True
    in_window = not (args.browser or args.no_browser)
    if in_window and args.port is not None:
        parser.error("--port goes with --browser or --no-browser")
    try:
        if in_window:
            return open_window(args)
        return open_projects(args)
    except (ValueError, OSError, HarnessError) as exc:
        print(f"mathfactory: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
