"""Release-only historical source admission and transactional rejection."""
from pathlib import Path
import sqlite3

import pytest

from src.db import Database


def test_nonrelease_v0_source_is_rejected_without_writes(tmp_path: Path) -> None:
    """A populated unsupported v0 database remains byte-identical on rejection."""
    path = tmp_path / 'unsupported.db'
    source = Path(__file__).resolve().parents[1] / 'src/db/schema_versions/v0.sql'
    with sqlite3.connect(path) as connection:
        connection.executescript(source.read_text())
        # An additional table makes this a concrete unsupported legacy writer.
        connection.execute("CREATE TABLE unversioned_extension (id INTEGER)")
    database = Database(f'sqlite:///{path}')
    before = path.read_bytes()
    try:
        with pytest.raises(RuntimeError, match='Unknown or partially upgraded'):
            database.migrate()
        assert path.read_bytes() == before
    finally:
        database.close()
