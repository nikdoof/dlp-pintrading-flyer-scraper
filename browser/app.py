import tempfile
from datetime import datetime

import git
from flask import Flask, Response, abort, render_template, send_file

app = Flask(__name__)

# Path to the git repository (current directory)
REPO_PATH = "."


def get_repo():
    """Get the git repository object"""
    try:
        return git.Repo(REPO_PATH)
    except git.exc.InvalidGitRepositoryError:
        raise Exception("Not a valid git repository")


@app.route("/")
def index():
    """Show list of commits"""
    repo = get_repo()
    commits = []

    # Get commits that modified the PDF file
    target_file = "download.disneylandparis.com-Pin-Trading_new-month-release.pdf.pdf"

    for commit in repo.iter_commits(paths=target_file, max_count=50):
        commit_info = {
            "hash": commit.hexsha,
            "short_hash": commit.hexsha[:8],
            "message": commit.message.strip(),
            "author": commit.author.name,
            "date": datetime.fromtimestamp(commit.committed_date),
            "has_file": any(
                item.a_path == target_file or item.b_path == target_file
                for item in commit.diff(commit.parents[0] if commit.parents else None)
            ),
        }
        commits.append(commit_info)

    return render_template("index.html", commits=commits, target_file=target_file)


@app.route("/commit/<commit_hash>")
def view_commit(commit_hash):
    """View details of a specific commit"""
    repo = get_repo()

    try:
        commit = repo.commit(commit_hash)
    except git.exc.BadName:
        abort(404)

    # Get file changes in this commit
    changes = []
    target_file = "download.disneylandparis.com-Pin-Trading_new-month-release.pdf.pdf"

    if commit.parents:
        diff = commit.diff(commit.parents[0])
        for item in diff:
            if item.a_path == target_file or item.b_path == target_file:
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
                "file_path": target_file,
                "old_file": None,
                "new_file": target_file,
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

    return render_template("commit.html", commit=commit_info, target_file=target_file)


@app.route("/file/<commit_hash>")
def download_file(commit_hash):
    """Download the PDF file from a specific commit"""
    repo = get_repo()

    try:
        commit = repo.commit(commit_hash)
    except git.exc.BadName:
        abort(404)

    target_file = "download.disneylandparis.com-Pin-Trading_new-month-release.pdf.pdf"

    try:
        # Get file content from the commit
        file_content = commit.tree[target_file].data_stream.read()

        # Create a temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
            tmp_file.write(file_content)
            tmp_file_path = tmp_file.name

        return send_file(
            tmp_file_path,
            as_attachment=True,
            download_name=f"{commit.hexsha[:8]}_{target_file}",
            mimetype="application/pdf",
        )

    except KeyError:
        abort(404)


@app.route("/pdf/<commit_hash>")
def view_pdf(commit_hash):
    """Serve the PDF file inline for viewing"""
    repo = get_repo()

    try:
        commit = repo.commit(commit_hash)
    except git.exc.BadName:
        abort(404)

    target_file = "download.disneylandparis.com-Pin-Trading_new-month-release.pdf.pdf"

    try:
        # Get file content from the commit
        file_content = commit.tree[target_file].data_stream.read()

        return Response(
            file_content,
            mimetype="application/pdf",
            headers={"Content-Disposition": "inline"},
        )

    except KeyError:
        abort(404)


def main():
    """Entry point for the application"""
    app.run(debug=True, host="0.0.0.0", port=5100)


if __name__ == "__main__":
    main()
