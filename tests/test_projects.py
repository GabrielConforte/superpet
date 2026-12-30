import os
import subprocess

import pytest

from superpet import phrases, projects
from superpet.projects import Commit, CommitWatcher, find_logs


def git(folder, *args):
    folder.mkdir(parents=True, exist_ok=True)
    who = {f"GIT_{role}_{key}": "test@example.com" for role in ("AUTHOR", "COMMITTER")
           for key in ("NAME", "EMAIL")}
    # Sin la configuración de quien corre los tests (firmas, hooks...).
    clean = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(
        ["git", *args], cwd=folder, env=os.environ | who | clean, check=True, capture_output=True
    )


def commit(folder, message):
    git(folder, "commit", "--allow-empty", "-m", message)


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "trabajo" / "tienda"
    git(folder, "init", "-b", "main")
    commit(folder, "viejo")
    return folder


@pytest.fixture
def watcher(repo, tmp_path):
    watcher = CommitWatcher(str(tmp_path))
    assert watcher.check() is None  # lo anterior a abrir la mascota no se festeja
    return watcher


def test_new_commit_is_seen_once(repo, watcher):
    commit(repo, "Agrega el carrito\n\nDetalle")
    assert watcher.check() == Commit("tienda", "Agrega el carrito")
    assert watcher.check() is None


def test_merge_counts_but_moving_around_does_not(repo, watcher):
    git(repo, "checkout", "-b", "pagos")
    git(repo, "commit", "--amend", "--allow-empty", "-m", "retocado")
    git(repo, "reset", "--soft", "HEAD")
    assert watcher.check() is None
    commit(repo, "Cobra")
    assert watcher.check().message == "Cobra"
    git(repo, "checkout", "main")
    assert watcher.check() is None
    git(repo, "merge", "--no-ff", "--allow-unrelated-histories", "pagos")
    assert watcher.check() == Commit("tienda", "fusión de pagos")


def test_new_project_is_found_later(repo, watcher, tmp_path, monkeypatch):
    other = tmp_path / "blog"
    git(other, "init")
    commit(other, "Primer paso")
    assert watcher.check() is None  # todavía no volvió a buscar
    monkeypatch.setattr(projects, "RESCAN_SECONDS", 0)
    assert watcher.check() == Commit("blog", "Primer paso")


def test_old_project_that_appears_is_not_news(repo, watcher, monkeypatch):
    monkeypatch.setattr(projects, "RESCAN_SECONDS", 0)
    monkeypatch.setattr(projects, "RECENT_SECONDS", -100)
    watcher._logs.clear()
    assert watcher.check() is None


def test_deleted_or_trimmed_log_is_harmless(repo, watcher):
    log = repo / ".git" / "logs" / "HEAD"
    log.write_bytes(b"")
    assert watcher.check() is None
    log.unlink()
    assert watcher.check() is None


def test_search_skips_dependencies_and_follows_worktrees(repo, tmp_path):
    git(tmp_path / "node_modules" / "algo", "init")
    git(repo, "worktree", "add", str(tmp_path / "copia"))
    assert {name for _, name in find_logs(tmp_path)} == {"tienda", "copia"}
    assert all(log.exists() for log, _ in find_logs(tmp_path))
    assert [name for _, name in find_logs(repo)] == ["tienda"]  # la carpeta ya es un proyecto


def test_without_folder_or_with_a_missing_one(tmp_path):
    assert CommitWatcher().check() is None
    assert CommitWatcher(str(tmp_path / "no-existe")).check() is None


def test_achievement_text():
    text = phrases.achievement(Commit("tienda", "Agrega pagos"))
    assert text == "Commit en tienda: «Agrega pagos»"
    assert phrases.achievement(Commit("tienda", "")) == "Commit en tienda"
