"""OpenAPI contract snapshot for ``/api/v1`` (Master Plan Section 15.4, item 7).

The snapshot is committed at ``contracts/openapi/openapi.v1.json``. A unit test fails when the
schema the code produces differs from it, and CI fails a pull request whose snapshot has a
breaking change against the base branch (a breaking change needs ``/api/v2`` or a compatibility
window). After an intended API change, regenerate the snapshot and commit it:

    uv run --locked python -m app.contract

``info.version`` is the contract's major version, not the release, so the snapshot does not
change with each release.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.core.config import AppEnv, Settings
from app.main import create_app

SNAPSHOT_PATH = Path(__file__).resolve().parents[3] / "contracts" / "openapi" / "openapi.v1.json"
CONTRACT_VERSION = "1"
REGENERATE = "uv run --locked python -m app.contract"


def render() -> str:
    """The OpenAPI schema as stable JSON text: sorted keys, two-space indent, ASCII only."""
    settings = Settings(app_env=AppEnv.DEVELOPMENT, release_version=CONTRACT_VERSION)
    schema = create_app(settings, readiness_checks=[]).openapi()
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write or check the OpenAPI contract snapshot.")
    parser.add_argument("--out", default=str(SNAPSHOT_PATH), help="snapshot file path")
    parser.add_argument(
        "--check", action="store_true", help="exit 1 if the file differs, instead of writing it"
    )
    args = parser.parse_args(argv)
    out = Path(str(args.out))
    expected = render()

    if bool(args.check):
        if out.is_file() and out.read_text(encoding="utf-8") == expected:
            return 0
        sys.stderr.write(f"{out} is missing or out of date. Regenerate it with: {REGENERATE}\n")
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(expected, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
