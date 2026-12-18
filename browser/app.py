from datetime import date, datetime
from io import BytesIO
import json
import os
import argparse
from pathlib import Path
import re

import git
from flask import Flask, Response, abort, redirect, render_template, send_file, url_for

app = Flask(__name__)

# Path to the git repository (will be set by command line argument)
REPO_PATH = "."
SNAPSHOT_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}\.pdf$")


def set_repo_path(path):
    """Set the repository path globally"""
    global REPO_PATH
    REPO_PATH = path


def get_repo():
    """Get the git repository object"""
    try:
        return git.Repo(REPO_PATH)
    except git.exc.InvalidGitRepositoryError:
        raise Exception(f"Not a valid git repository: {REPO_PATH}")


def get_archive_dir():
    """Return the current checkout's flyer archive directory."""
    return Path(REPO_PATH) / "flyers"


def archive_path(snapshot_date):
    """Resolve a date-only archive filename, rejecting invalid dates and paths."""
    if not SNAPSHOT_NAME.fullmatch(f"{snapshot_date}.pdf"):
        abort(404)
    try:
        date.fromisoformat(snapshot_date)
    except ValueError:
        abort(404)

    path = get_archive_dir() / f"{snapshot_date}.pdf"
    if not path.is_file():
        abort(404)
    return path


def load_config():
    """Load configuration from .scrape-project.json file"""
    config_path = os.path.join(REPO_PATH, '.scrape-project.json')
    default_config = {
        'project': 'PDF File Browser',
        'description': 'Track changes to PDF files in this repository over time'
    }

    try:
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                config = json.load(f)
                # Merge with defaults to ensure all keys exist
                return {**default_config, **config}
    except (json.JSONDecodeError, IOError):
        # If file exists but is invalid, fall back to defaults
        pass

    return default_config


def get_pdf_files():
    """Get date-named PDF snapshots present in the current flyers archive."""
    archive_dir = get_archive_dir()
    if not archive_dir.is_dir():
        return []

    paths = []
    for path in archive_dir.iterdir():
        if not path.is_file() or not SNAPSHOT_NAME.fullmatch(path.name):
            continue
        try:
            date.fromisoformat(path.stem)
        except ValueError:
            continue
        paths.append(f"flyers/{path.name}")

    # ISO dates sort chronologically when compared as strings.
    return sorted(paths, reverse=True)


@app.route("/")
def index():
    """Show list of PDF files in the repository"""
    config = load_config()
    pdf_files = get_pdf_files()

    # Get basic info for each PDF file
    file_info = []
    repo = get_repo()

    for pdf_file in pdf_files:
        try:
            # Get all commits for this file to count them
            commits = list(repo.iter_commits(paths=pdf_file))
        except (git.exc.GitCommandError, ValueError):
            # If there's an issue getting commit info, still show the file
            commits = []

        latest_commit = commits[0] if commits else None
        file_info.append({
            'path': pdf_file,
            'name': pdf_file.split('/')[-1],  # Just the filename
            'snapshot_date': Path(pdf_file).stem,
            'last_modified': (
                datetime.fromtimestamp(latest_commit.committed_date) if latest_commit else None
            ),
            'last_commit_hash': latest_commit.hexsha[:8] if latest_commit else None,
            'last_commit_message': latest_commit.message.strip() if latest_commit else 'Not committed yet',
            'commit_count': len(commits),
        })

    return render_template("file_list.html", files=file_info, config=config)


@app.route("/flyer/<snapshot_date>")
def flyer_history(snapshot_date):
    """Open a snapshot's Git history using its date-only archive URL."""
    archive_path(snapshot_date)
    return redirect(url_for("file_history", file_path=f"flyers/{snapshot_date}.pdf"))


@app.route("/flyer/<snapshot_date>/download")
def flyer_download(snapshot_date):
    """Download a snapshot from the current working tree."""
    path = archive_path(snapshot_date)
    return send_file(path, as_attachment=True, download_name=path.name, mimetype="application/pdf")


@app.route("/flyer/<snapshot_date>/preview")
def flyer_preview(snapshot_date):
    """Preview a snapshot from the current working tree."""
    path = archive_path(snapshot_date)
    return send_file(path, mimetype="application/pdf", as_attachment=False)


@app.route("/file/<path:file_path>")
def file_history(file_path):
    """Show commit history for a specific file"""
    config = load_config()
    repo = get_repo()
    commits = []

    for commit in repo.iter_commits(paths=file_path, max_count=50):
        commit_info = {
            "hash": commit.hexsha,
            "short_hash": commit.hexsha[:8],
            "message": commit.message.strip(),
            "author": commit.author.name,
            "date": datetime.fromtimestamp(commit.committed_date),
            "has_file": any(
                item.a_path == file_path or item.b_path == file_path
                for item in commit.diff(commit.parents[0] if commit.parents else None)
            ),
        }
        commits.append(commit_info)

    current_snapshot = None
    if file_path.startswith("flyers/"):
        current_name = Path(file_path).name
        snapshot_date = Path(current_name).stem
        if SNAPSHOT_NAME.fullmatch(current_name):
            try:
                date.fromisoformat(snapshot_date)
                if (get_archive_dir() / current_name).is_file():
                    current_snapshot = snapshot_date
            except ValueError:
                # Ignore non-date archive paths; Git history remains available.
                pass

    return render_template(
        "index.html",
        commits=commits,
        target_file=file_path,
        current_snapshot=current_snapshot,
        config=config,
    )


@app.route("/commit/<commit_hash>/<path:file_path>")
def view_commit(commit_hash, file_path):
    """View details of a specific commit for a specific file"""
    config = load_config()
    repo = get_repo()

    try:
        commit = repo.commit(commit_hash)
    except git.exc.BadName:
        abort(404)

    # Get file changes in this commit
    changes = []

    if commit.parents:
        diff = commit.diff(commit.parents[0])
        for item in diff:
            if item.a_path == file_path or item.b_path == file_path:
                change_info = {
                    "type": item.change_type,
                    "file_path": item.b_path or item.a_path,
                    "old_file": item.a_path,
                    "new_file": item.b_path,
                }
                changes.append(change_info)
    else:
        # Initial commit
        changes = [
            {
                "type": "A",
                "file_path": file_path,
                "old_file": None,
                "new_file": file_path,
            }
        ]

    commit_info = {
        "hash": commit.hexsha,
        "short_hash": commit.hexsha[:8],
        "message": commit.message.strip(),
        "author": commit.author.name,
        "date": datetime.fromtimestamp(commit.committed_date),
        "changes": changes,
    }

    return render_template("commit.html", commit=commit_info, target_file=file_path, config=config)


@app.route("/download/<commit_hash>/<path:file_path>")
def download_file(commit_hash, file_path):
    """Download the PDF file from a specific commit"""
    repo = get_repo()

    try:
        commit = repo.commit(commit_hash)
    except git.exc.BadName:
        abort(404)

    try:
        # Get file content from the commit
        file_content = commit.tree[file_path].data_stream.read()

        return send_file(
            BytesIO(file_content),
            as_attachment=True,
            download_name=f"{commit.hexsha[:8]}_{file_path.split('/')[-1]}",
            mimetype="application/pdf",
        )

    except KeyError:
        abort(404)


@app.route("/pdf/<commit_hash>/<path:file_path>")
def view_pdf(commit_hash, file_path):
    """Serve the PDF file inline for viewing"""
    repo = get_repo()

    try:
        commit = repo.commit(commit_hash)
    except git.exc.BadName:
        abort(404)

    try:
        # Get file content from the commit
        file_content = commit.tree[file_path].data_stream.read()

        return Response(
            file_content,
            mimetype="application/pdf",
            headers={"Content-Disposition": "inline"},
        )

    except KeyError:
        abort(404)


def main():
    """Entry point for the application"""
    parser = argparse.ArgumentParser(description="Browse PDF files in a git repository")
    parser.add_argument(
        "repo_path",
        nargs="?",
        default=".",
        help="Path to the git repository (default: current directory)"
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Host to bind to (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5100,
        help="Port to bind to (default: 5100)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug mode"
    )

    args = parser.parse_args()

    # Validate and set repository path
    repo_path = os.path.abspath(args.repo_path)
    if not os.path.exists(repo_path):
        print(f"Error: Repository path does not exist: {repo_path}")
        return 1

    if not os.path.exists(os.path.join(repo_path, ".git")):
        print(f"Error: Not a git repository: {repo_path}")
        return 1

    set_repo_path(repo_path)
    print(f"Starting browser for repository: {repo_path}")
    print(f"Server will be available at: http://{args.host}:{args.port}")

    app.run(debug=args.debug, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    exit(main())
