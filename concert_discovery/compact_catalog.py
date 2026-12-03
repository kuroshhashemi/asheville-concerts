"""Compact disposable HTML caches before publishing, preserving catalog evidence."""
import sqlite3
from pathlib import Path
from concert_discovery.storage import DATABASE_PATH
from concert_discovery.source_links import encode_markup


def compact(db_path=DATABASE_PATH):
    path = Path(db_path)
    before = path.stat().st_size
    with sqlite3.connect(path) as connection:
        exists = connection.execute("SELECT 1 FROM sqlite_master WHERE name='identity_page_cache'").fetchone()
        if exists:
            # Keep seven days; durable identity evidence lives elsewhere.
            connection.execute("DELETE FROM identity_page_cache WHERE checked_at < datetime('now','-7 days')")
            for url, markup in connection.execute("SELECT url,markup FROM identity_page_cache").fetchall():
                if markup and not markup.startswith('zlib64:'):
                    connection.execute("UPDATE identity_page_cache SET markup=? WHERE url=?", (encode_markup(markup), url))
        connection.commit()
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='event_page_cache'").fetchone():
            # Description enrichment only reuses successful pages for 30 days
            # and failed attempts for one day. Keep extracted evidence separately.
            connection.execute('''DELETE FROM event_page_cache
                WHERE julianday(checked_at) < julianday('now',
                    CASE WHEN state='failed' THEN '-1 day' ELSE '-30 days' END)''')
            for url, markup in connection.execute('SELECT source_url,markup FROM event_page_cache').fetchall():
                if markup and not markup.startswith('zlib64:'):
                    connection.execute('UPDATE event_page_cache SET markup=? WHERE source_url=?',(encode_markup(markup),url))
            connection.commit()
        connection.execute('VACUUM')
    after = path.stat().st_size
    print(f'Catalog compacted: {before:,} -> {after:,} bytes')
    if after >= 95_000_000:
        raise RuntimeError('Catalog remains too large to publish safely; preserve the previous published catalog.')
    return before, after


if __name__ == '__main__':
    compact()
