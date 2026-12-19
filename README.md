A saved container identification is eleven characters, and the final digit is present but not calculated.

![Checks](https://github.com/bde-labs/container-id-check/actions/workflows/checks.yml/badge.svg)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)
![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

Run from a checkout containing the samples:

```sh
uvx --from git+https://github.com/bde-labs/container-id-check container-id-check samples/clean.txt
pipx install git+https://github.com/bde-labs/container-id-check
python3 -B -m container_id_check samples/clean.txt
```

The clean sample prints `container BICU1234565`. The failing sample prints `error bad-category`.

## What it checks

The file contains eleven bytes, optionally followed by one LF. Only ASCII uppercase letters and digits are allowed. The first four bytes are letters and the last seven are digits. The fourth letter is the equipment category: `U`, `J`, or `Z`. The final digit is kept and is not calculated.

## Scope and non-goals

No register is contacted. Display spaces are rejected. The size and type code and the 100 mm marking height are not checked.

## Contributing

Issues, fixtures, and pull requests are welcome.
