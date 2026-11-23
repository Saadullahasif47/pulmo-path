"""Check that a CycloneDX SBOM lists every locked dependency at its locked version.

Master Plan Section 15.4, item 9. Without this check, an SBOM that misses a lockfile (for example
after a scanner change) would pass silently. Usage, from the repository root:

    python3 .github/scripts/check_sbom.py sbom.cdx.json uv.lock package-lock.json

Exit status 1 lists every package that is missing or has a different version.
"""

import json
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote

Package = tuple[str, str, str]  # (purl type, name, version)


def sbom_packages(path: Path) -> set[Package]:
    found: set[Package] = set()
    for component in json.loads(path.read_text(encoding="utf-8")).get("components", []):
        purl = component.get("purl")
        if not isinstance(purl, str) or not purl.startswith("pkg:"):
            continue
        body = unquote(purl[len("pkg:") :]).split("?", 1)[0].split("#", 1)[0]
        kind, _, rest = body.partition("/")
        name, _, version = rest.rpartition("@")
        found.add((kind, name.lower(), version))
    return found


def uv_packages(path: Path) -> set[Package]:
    lock = tomllib.loads(path.read_text(encoding="utf-8"))
    return {
        ("pypi", str(entry["name"]).lower(), str(entry["version"]))
        for entry in lock.get("package", [])
        if "registry" in entry.get("source", {})  # workspace members are not dependencies
    }


def npm_packages(path: Path) -> set[Package]:
    packages: dict[str, dict[str, object]] = json.loads(path.read_text(encoding="utf-8"))[
        "packages"
    ]
    locked: set[Package] = set()
    for key, entry in packages.items():
        if not key.startswith("node_modules/") and "/node_modules/" not in key:
            continue  # the root and workspace members
        if entry.get("link") is True:
            continue  # a symlink to a workspace member
        name = str(entry.get("name") or key.rsplit("node_modules/", 1)[1])
        locked.add(("npm", name.lower(), str(entry["version"])))
    return locked


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        sys.stderr.write(__doc__ or "")
        return 2
    sbom = sbom_packages(Path(argv[1]))
    locked = uv_packages(Path(argv[2])) | npm_packages(Path(argv[3]))
    missing = sorted(locked - sbom)

    for kind, name, version in missing:
        sys.stdout.write(f"missing from SBOM: {kind} {name} {version}\n")
    sys.stdout.write(
        f"{len(locked) - len(missing)} of {len(locked)} locked packages listed "
        f"({len(sbom)} components in the SBOM)\n"
    )
    return 1 if missing or not locked else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
