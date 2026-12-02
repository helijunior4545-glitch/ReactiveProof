"""Isolated SQLite database for LiveServer browser tests only."""
import os
from pathlib import Path
from tempfile import mkdtemp
from .settings_local import *  # noqa: F403,E402

# In-memory SQLite is shared by Django's test and LiveServer threads.
# A unique file-backed test database gives each connection its own transaction.
# Django destroys the test database at teardown.
_test_dir = Path(mkdtemp(prefix="reactiveproof-browser-"))
DATABASES["default"]["TEST"] = {"NAME": str(_test_dir / "test.sqlite3")}
