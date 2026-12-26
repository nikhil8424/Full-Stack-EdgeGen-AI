import os
import tempfile
from pathlib import Path
import pytest

_directory = tempfile.TemporaryDirectory()
os.environ["EDGEGEN_DATABASE_URL"] = "sqlite:///" + (Path(_directory.name) / "test.db").as_posix()


@pytest.fixture(scope="session", autouse=True)
def close_database():
    yield
    from backend.db import engine
    engine.dispose()
    _directory.cleanup()
