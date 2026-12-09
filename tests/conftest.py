"""Shared pytest fixtures."""
import sqlite3

import pytest


@pytest.fixture
def sample_db(tmp_path):
    """A tiny Chinook-like SQLite file in a temp folder.

    It has to be a real file, not :memory:, because db.py opens the
    database through a read-only file: URI. pytest deletes tmp_path
    afterwards, and your real chinook.sqlite is never touched.
    """
    path = tmp_path / "sample.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE Artist (
            ArtistId INTEGER PRIMARY KEY,
            Name NVARCHAR(120)
        );
        CREATE TABLE Album (
            AlbumId INTEGER PRIMARY KEY,
            Title NVARCHAR(160) NOT NULL,
            ArtistId INTEGER NOT NULL,
            FOREIGN KEY (ArtistId) REFERENCES Artist (ArtistId)
        );
        INSERT INTO Artist (ArtistId, Name) VALUES
            (1, 'AC/DC'), (2, 'Accept'), (3, 'Aerosmith');
        INSERT INTO Album (AlbumId, Title, ArtistId) VALUES
            (1, 'Highway', 1), (2, 'Fast', 2), (3, 'Faster', 2), (4, 'Ones', 3);
        """
    )
    conn.commit()
    conn.close()
    return path