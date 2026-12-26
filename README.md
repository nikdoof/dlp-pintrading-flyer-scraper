# Scheduled scraper

Scrapes http://download.disneylandparis.com/Pin-Trading_new-month-release.pdf
and saves changed PDF snapshots in `flyers/` with a date-only filename, for
example `flyers/2026-12-18.pdf`. Unchanged PDFs are skipped, and if the scraper
runs again on the same UTC date, it keeps the existing file rather than
overwriting it.

The previous PDF revisions have also been exported from Git history as
date-named files in `flyers/`.

Run a scrape manually with:

```shell
./scrape.sh
```

## Browser

A simple Flask based browser of the repo is included:

```shell-session
$ uv run browser
Using CPython 3.12.11
Creating virtual environment at: .venv
Installed 11 packages in 7ms
 * Serving Flask app 'browser.app'
 * Debug mode: on
WARNING: This is a development server. Do not use it in a production deployment. Use a production WSGI server instead.
 * Running on all addresses (0.0.0.0)
 * Running on http://127.0.0.1:5100
  ```

The browser lists date-named PDFs currently present in `flyers/`, including
uncommitted snapshots. Each date has a current-file preview and download, plus
Git history when that archive path has been committed. Older paths remain
available through their Git history URLs, but are not shown as current archive
snapshots.
