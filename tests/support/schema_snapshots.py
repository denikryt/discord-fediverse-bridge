"""Load immutable production schema snapshots for historical migration scenarios."""
from pathlib import Path
import sqlite3

SCHEMA_DIRECTORY = Path(__file__).resolve().parents[2] / 'src/db/schema_versions'


def create_schema_database(path: Path, version: int) -> None:
    """Create an isolated historical database with its exact version header."""
    # Historical input must remain independent of the current ORM metadata.
    with sqlite3.connect(path) as connection:
        connection.executescript((SCHEMA_DIRECTORY / f'v{version}.sql').read_text())
