"""Check local-only development health without credentials or raw error output."""

import json
import urllib.error
import urllib.request


def main() -> int:
    failed = False
    for endpoint in ["live", "ready"]:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:8000/api/v1/health/{endpoint}", timeout=10
            ) as response:
                code = response.status
        except urllib.error.HTTPError as error:
            code = error.code
        except (urllib.error.URLError, TimeoutError):
            code = None
        print(
            json.dumps(
                {
                    "check": endpoint,
                    "http_status": code,
                    "status": "PASS" if code == 200 else "FAIL",
                }
            )
        )
        failed |= code != 200
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
