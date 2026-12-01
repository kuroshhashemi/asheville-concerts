"""Persist safe diagnostics without saving exception text or credentials."""
def ensure_detail_column(connection, table):
    columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    if "detail" not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN detail TEXT")


def browser_failure(http_status, markup, stage, timed_out):
    if http_status == 429:
        return "Ticket provider rate-limited the browser (HTTP 429)."
    if http_status in (401, 403):
        return f"Ticket provider refused browser access (HTTP {http_status})."
    if http_status and http_status >= 400:
        return f"Ticket page returned HTTP {http_status}."
    text = markup.casefold()
    if any(marker in text for marker in ("confirm you're not a bot", "please verify you are a human", "<title>just a moment", "<title>access denied")):
        return "Ticket page showed an automated access challenge."
    if timed_out:
        if stage == "navigation":
            return "Browser timed out loading the ticket page."
        return "Ticket page loaded, but the expected ticket controls did not appear before timeout."
    if stage == "extraction" and markup:
        return "Ticket page loaded, but no supported price or availability notice could be extracted."
    return "Browser failed while "+("loading the ticket page." if stage == "navigation" else "reading the ticket page.")
