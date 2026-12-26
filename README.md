# Disneyland Paris Pin Trading Flyer Archive

This repository pulls the latest Disneyland Paris Pin Trading release flyer
from [the official PDF URL](http://download.disneylandparis.com/Pin-Trading_new-month-release.pdf)
and archives each changed version in `flyers/`. New flyers are usually released
once a month, at the beginning of the month. Each saved PDF gets a date-based
filename, such as `flyers/2026-12-18.pdf`; unchanged downloads are skipped, so
the archive keeps distinct flyer versions rather than daily copies.

The archive also includes earlier PDF revisions recovered from Git history.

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
