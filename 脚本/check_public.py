"""Read-only checks for the public working set or exact Git index."""
import argparse
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "local path": r"(?i)(?:\b[a-z]:[\\/]|/(?:home|Users|Volumes|mnt)/[^/\s]+/|\\\\[\w.-]+\\[\w.-]+)",
    "private host": r"(?i)(?<![\d.])(?:10|127|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2,3}(?![\d.])|https?://localhost\b",
    "email": r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b",
    "signed URL": r"(?i)[?&](?:signature|sig|token|access_token|x-amz-signature|x-goog-signature|auth_key)=[^&\s]+",
    "URL credentials": r"(?i)https?://[^/\s@]+:[^/\s@]+@",
    "private key": r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    "credential": r"(?:gh[pousr]_|github_pat_|sk-|AKIA)[A-Za-z0-9_-]{16,}",
    "assigned secret": r"""(?i)\b(?:api[_-]?key|password|secret|access_token|authorization)["']?\s*[:=]\s*["']?[^\s"']{6,}""",
}
BLOCKED = {"private", "outputs", "_backup", "data", ".git", ".venv", "node_modules"}


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout


def allowed(ignore):
    return {line[2:] for line in ignore.splitlines() if line.startswith("!/")}


def inspect_file(name, raw):
    path = PurePosixPath(name.lower())
    if (set(path.parts) & BLOCKED or path.name.startswith(".env")
            or path.suffix in {".key", ".pem", ".pfx", ".p12"}):
        return ["restricted path"]
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return ["non-UTF-8 file"]
    if "\0" in text:
        return ["binary file"]
    return [f"{n} {label}" for n, line in enumerate(text.splitlines(), 1)
            for label, pattern in RULES.items() if re.search(pattern, line)]


def snapshot(index):
    if index:
        entries = git("ls-files", "--stage", "-z").decode().split("\0")
        files = {}
        for entry in filter(None, entries):
            meta, name = entry.split("\t", 1)
            mode, oid, stage = meta.split()
            if mode not in ("100644", "100755") or stage != "0":
                raise ValueError("Index contains a link, submodule or unresolved conflict")
            files[name] = oid
        return files
    names = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return dict.fromkeys(filter(None, names.decode().split("\0")))


def check(index):
    files = snapshot(index)
    if ".gitignore" not in files:
        raise ValueError("Missing .gitignore in the selected snapshot")

    def read(name):
        if index:
            return git("cat-file", "blob", files[name])
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError("Working set contains a link or missing file")
        return path.read_bytes()

    expected = allowed(read(".gitignore").decode("utf-8-sig"))
    errors = 0
    for name in sorted(set(files) ^ expected):
        print("Missing allowed file:" if name in expected else "Unexpected file:", ascii(name))
        errors += 1
    for name in sorted(set(files) & expected):
        for finding in inspect_file(name, read(name)):
            print(f"{name!r}: {finding}")
            errors += 1
    print(f"{'index' if index else 'working tree'}: {len(files)} files, {errors} findings")
    return int(bool(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", action="store_true", help="Read staged blobs, including unchanged files")
    try:
        sys.exit(check(parser.parse_args().index))
    except ValueError as exc:
        sys.exit(str(exc))
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Cannot read Git snapshot. Check Git installation and file access.")
