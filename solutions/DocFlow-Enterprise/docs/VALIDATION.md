# Local verification

I checked each stack version independently. The unit tests use mocked AWS clients. The [acceptance matrix](TESTING.md) links to the separate deployment evidence.

| Stack version | Mocked tests | Template check |
| --- | ---: | --- |
| Foundation | 13 | Passed |
| Malware protection | 18 | Passed |
| Employee portal | 27 | Passed |

## Reproduce the checks

From each infrastructure version directory, use Python 3 with PyYAML installed.

```bash
python3 scripts/build_template.py
python3 tests/check_template.py
python3 -m unittest discover -s tests -p 'test_local.py' -v
```

The optional portal test in `tests/test_browser.py` uses Playwright and Chromium with mocked endpoints. It is separate from the unit tests above.

## Interactive architecture

From `architecture/explorer-source`, run the following checks with Python 3 and Node.js.

```bash
python3 source/build.py
python3 source/test.py
node source/test-logic.cjs
```

The structural test checks component placement, connection routes and icon data. The interaction test exercises focus, related components and view changes using a simulated browser document.
