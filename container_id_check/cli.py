"""Command line interface for one saved identification."""

import os
import stat
import sys

USAGE = "usage: python3 -B -m container_id_check FILE\n"
HELP = USAGE + "Check one saved container identification and print container or error.\n"


def read_file(path: str) -> tuple[str, bytes]:
    if stat.S_ISLNK(os.lstat(path).st_mode):
        return "symlink", b""
    fd = os.open(path, os.O_RDONLY)
    try:
        return "file", os.read(fd, 65)
    finally:
        os.close(fd)


def main(argv: list[str] = None, stdout: object = None,
         stderr: object = None, reader: object = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if stdout is None:
        stdout = sys.stdout
    if stderr is None:
        stderr = sys.stderr
    if reader is None:
        reader = read_file
    if len(argv) == 1 and argv[0] in ("-h", "--help"):
        stdout.write(HELP)
        return 0
    if (len(argv) != 1 or "\n" in argv[0] or "\r" in argv[0]
            or (argv[0].startswith("-") and argv[0] != "-")):
        stderr.write(USAGE)
        return 2
    try:
        kind, data = reader(argv[0])
    except OSError:
        stdout.write("error unreadable\n")
        return 1
    if kind == "symlink":
        error = "symlink"
    elif len(data) > 64:
        error = "too-large"
    else:
        if data.endswith(b"\n"):
            data = data[:-1]
        if any(not (65 <= byte <= 90 or 48 <= byte <= 57) for byte in data):
            error = "bad-char"
        elif len(data) != 11:
            error = "bad-length"
        elif (any(not 65 <= byte <= 90 for byte in data[:4]) or
              any(not 48 <= byte <= 57 for byte in data[4:])):
            error = "bad-shape"
        elif data[3] not in b"UJZ":
            error = "bad-category"
        else:
            stdout.write("container " + data.decode("ascii") + "\n")
            return 0
    stdout.write("error " + error + "\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
