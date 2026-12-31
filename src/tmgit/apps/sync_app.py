import subprocess
import sys

from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from typer import Typer, echo, progressbar
from rich import print

from tmgit.apps.config import load_config
from tmgit.helpers.constants import HELP_SYNC_CURRENT, HELP_SYNC_REPO, HELP_SYNC_WS
from tmgit.helpers.exceptions import IsNotDirectory, IsNotGitRepository
from tmgit.helpers.git_operations import err_console, sync_repo

app: Typer = Typer(no_args_is_help=True)


@contextmanager
def _workspace_logs():
    if not sys.stderr.isatty():
        yield
        return

    # Keep the bar visible while Git runs. Erase it before replaying this
    # directory's messages; Typer draws the next frame below the logs.
    messages = []

    class LogStream:
        def __init__(self, stream):
            self.stream = stream

        def isatty(self):
            return self.stream.isatty()

        def write(self, text):
            messages.append((self.stream, text))
            return len(text)

        def flush(self):
            pass

    try:
        with redirect_stdout(LogStream(sys.stdout)), redirect_stderr(LogStream(sys.stderr)):
            yield
    finally:
        echo("\r\033[2K", file=sys.stderr, nl=False, color=True)
        for stream, text in messages:
            stream.write(text)
            stream.flush()


# TODO:
# - move git operations to its own app, extract generic functions, keep private ones
@app.command(help=HELP_SYNC_WS)
def ws(name: str):
    config = load_config()
    if name in config:
        ws_location = config[name]
        repo_list = subprocess.run(
            ["find", ws_location, "-maxdepth", "1", "-type", "d"],
            capture_output=True,
            text=True,
        ).stdout.split("\n")
        # Remove the directory itself and usual empty string at the end
        repo_list.remove(ws_location)
        repo_list.remove("")
        if not repo_list:
            err_console.print("No directories to sync.")
            return
        count = len(repo_list)
        noun = "directory" if count == 1 else "directories"
        with progressbar(
            repo_list,
            label=f"Checking {count} {noun}",
            show_pos=True,
            width=0,
            item_show_func=lambda path: Path(path).name if path is not None else None,
            file=sys.stderr,
        ) as directories:
            for repo_path in directories:
                with _workspace_logs():
                    try:
                        sync_repo(repo_path)
                    except IsNotDirectory:
                        print(
                            f"[yellow]WARNING[/yellow]: path {repo_path} is not a directory."
                        )
                        print(f"INFO: Ignoring {repo_path}")
                    except IsNotGitRepository:
                        print(
                            f"[yellow]WARNING[/yellow]: path {repo_path} is not a git repository."
                        )
                        print(f"INFO: Ignoring {repo_path}")
        return
    err_console.print("ERROR: name doesn't exist")
    exit(1)


@app.command(help=HELP_SYNC_CURRENT)
def current():
    try:
        sync_repo(repo_path = str(Path.cwd()), current=True)
    except IsNotGitRepository:
        print(f"[red]ERROR:[/red] This directory is not a repository.")
        exit(1)

@app.command(help=HELP_SYNC_REPO)
def repo():
    try:
        sync_repo(str(Path.cwd()))
    except IsNotGitRepository:
        print(f"[red]ERROR:[/red] This directory is not a repository.")
        exit(1)
