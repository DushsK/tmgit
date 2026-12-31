import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from tmgit.apps import sync_app
from tmgit.helpers import git_operations as git


class SyncTests(unittest.TestCase):
    def test_current_pulls_the_checked_out_branch_from_origin(self):
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git", "init", "-q", "-b", "feature/example", repo], check=True)
            with patch.object(git, "_execute") as execute:
                execute.return_value.returncode = 0
                git.sync_repo(repo, current=True)

            execute.assert_called_once_with(
                ["git", "pull", "origin", "feature/example"], work_dir=repo
            )

    def test_detached_head_does_not_pull_the_remote_default(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".git").mkdir()
            with patch.object(git, "_find_current", return_value=""), patch.object(
                git, "_execute"
            ) as execute:
                git.sync_repo(repo, current=True)

            execute.assert_not_called()


class WorkspaceProgressTests(unittest.TestCase):
    def test_progress_precedes_each_attempt_including_skips(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as output:
            for name in ("first", "two words", "last"):
                (Path(root) / name).mkdir()
            attempts = []

            def attempt(path):
                attempts.append(Path(path).name)
                expected = f"Checking directory {len(attempts)}/3: {attempts[-1]}"
                self.assertIn(expected, output.getvalue())
                if len(attempts) == 1:
                    raise sync_app.IsNotGitRepository()
                if len(attempts) == 2:
                    raise sync_app.IsNotDirectory()

            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo", side_effect=attempt):
                sync_app.ws("demo")
            self.assertCountEqual(attempts, ["first", "two words", "last"])
            self.assertEqual(output.getvalue().count("Checking directory"), 3)

    def test_empty_workspace(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as output:
            with patch.object(sync_app, "load_config", return_value={"demo": root}), \
                    patch.object(sync_app, "sync_repo") as sync:
                sync_app.ws("demo")
            sync.assert_not_called()
            self.assertIn("No directories to sync.", output.getvalue())
