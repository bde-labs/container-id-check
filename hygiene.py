"""Check project files without creating files."""

import os
import stat
import sys


def scan(root: str, listdir: object = os.listdir, lstat: object = os.lstat,
         read: object = None) -> bool:
    if read is None:
        def read(path: str) -> bytes:
            with open(path, "rb") as file:
                return file.read()

    def visit(path: str) -> bool:
        mode = lstat(path).st_mode
        name = os.path.basename(path)
        if stat.S_ISLNK(mode) or name == "__pycache__":
            return False
        if name == ".git" and (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
            return True
        if stat.S_ISDIR(mode):
            return all(visit(os.path.join(path, child)) for child in listdir(path))
        if not stat.S_ISREG(mode):
            return False
        data = read(path)
        if b"\0" in data:
            return False
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            return False
        return True

    try:
        return visit(root)
    except OSError:
        return False


if __name__ == "__main__":
    if not scan("."):
        print("Project hygiene check failed", file=sys.stderr)
        sys.exit(1)
