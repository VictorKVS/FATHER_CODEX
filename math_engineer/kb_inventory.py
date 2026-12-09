"""Read-only local book inventory. Python 3.10+; no network."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import stat

EXTENSIONS = {".pdf", ".epub", ".djvu", ".fb2", ".docx", ".txt", ".md", ".chm", ".mobi", ".azw3"}
SKIP = {"quarantine", ".git", "_symlink_test", "node_modules", ".venv"}

def linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 1024)

def inventory(roots):
    for root in roots:
        root = Path(os.path.abspath(root))
        def row(path, status, info=None, digest=""):
            return dict(root=str(root), path=str(path), size=info.st_size if info else "",
                        extension=path.suffix.lower(), last_write_utc=(
                            __import__("datetime").datetime.fromtimestamp(info.st_mtime,
                            __import__("datetime").timezone.utc).isoformat() if info else ""),
                        sha256=digest, status=status)
        stack = [root]
        while stack:
            path = stack.pop()
            try:
                info = path.lstat()
                if linked(info) or any(p.lower() in SKIP for p in path.parts):
                    yield row(path, "SKIPPED", info)
                elif stat.S_ISDIR(info.st_mode):
                    stack.extend(sorted(path.iterdir(), reverse=True))
                elif stat.S_ISREG(info.st_mode) and path.suffix.lower() in EXTENSIONS:
                    h = hashlib.sha256()
                    with path.open("rb") as f:
                        for chunk in iter(lambda: f.read(1024 * 1024), b""):
                            h.update(chunk)
                    after = path.lstat()
                    if linked(after) or (info.st_size, info.st_mtime_ns, info.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
                        yield row(path, "CHANGED", info)
                    else:
                        yield row(path, "FOUND", info, h.hexdigest())
            except OSError:
                yield row(path, "ERROR")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    for root in args.root:
        if out.is_relative_to(Path(root).resolve()):
            parser.error("output must be outside scanned roots")
    counts = {}
    hashes = {}
    with out.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["root","path","size","extension","last_write_utc","sha256","status"])
        writer.writeheader()
        for row in inventory(args.root):
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            if row["sha256"]:
                hashes[row["sha256"]] = hashes.get(row["sha256"], 0) + 1
            # Protect spreadsheet consumers from formula injection.
            writer.writerow({k: "'" + v if isinstance(v,str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v for k,v in row.items()})
    print("Counts:", counts)
    print("Duplicate hash groups:", sum(n > 1 for n in hashes.values()))
    print("Unique content hashes:", len(hashes))
    return 2 if counts.get("ERROR") or counts.get("CHANGED") else 0

if __name__ == "__main__":
    raise SystemExit(main())
