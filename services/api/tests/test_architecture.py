"""Module boundaries from ADR-001, checked on every build (its "import-rule check in CI").

- No domain imports another domain's ``repo`` or ``engine``; other domains use ``service`` and
  ``schemas`` only.
- ``engine.py`` modules stay pure: no database, HTTP, framework or cache imports.
- Routers and workers are entry points: they never import a ``repo`` or an ``engine``.
- ``core`` is the base layer and imports no domain, router or integration.
- External HTTP is reached only through ``app.integrations``.
"""

import ast
from collections.abc import Iterator
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
IMPURE_FOR_ENGINES = ("sqlalchemy", "fastapi", "starlette", "httpx", "redis", "asyncpg")


def _module_name(path: Path) -> str:
    parts = path.relative_to(APP.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports() -> Iterator[tuple[str, str]]:
    """(importing module, imported module) for every import in the app package."""
    for path in APP.rglob("*.py"):
        importer = _module_name(path)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    yield importer, alias.name
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                yield importer, node.module
                for alias in node.names:
                    yield importer, f"{node.module}.{alias.name}"


def _domain_of(module: str) -> str | None:
    parts = module.split(".")
    return parts[2] if len(parts) > 2 and parts[:2] == ["app", "domains"] else None


def _is_layer(module: str, layer: str) -> bool:
    return module.split(".")[-1] == layer


def test_the_import_graph_is_not_empty() -> None:
    assert sum(1 for _ in _imports()) > 100


def test_no_domain_reaches_into_another_domains_repo_or_engine() -> None:
    violations = [
        (importer, imported)
        for importer, imported in _imports()
        if (theirs := _domain_of(imported)) is not None
        and _domain_of(importer) not in (None, theirs)
        and (_is_layer(imported, "repo") or _is_layer(imported, "engine"))
    ]
    assert violations == []


def test_engines_are_pure() -> None:
    violations = [
        (importer, imported)
        for importer, imported in _imports()
        if _is_layer(importer, "engine")
        and (
            imported.split(".")[0] in IMPURE_FOR_ENGINES
            or imported.startswith(("app.core.db", "app.integrations"))
        )
    ]
    assert violations == []


def test_routers_and_workers_are_entry_points_only() -> None:
    violations = [
        (importer, imported)
        for importer, imported in _imports()
        if importer.startswith(("app.routers", "app.workers"))
        and _domain_of(imported) is not None
        and (_is_layer(imported, "repo") or _is_layer(imported, "engine"))
    ]
    assert violations == []


def test_core_imports_no_domain_router_or_integration() -> None:
    violations = [
        (importer, imported)
        for importer, imported in _imports()
        if importer.startswith("app.core")
        and imported.startswith(("app.domains", "app.routers", "app.integrations"))
    ]
    assert violations == []


def test_external_http_goes_through_integrations() -> None:
    violations = [
        (importer, imported)
        for importer, imported in _imports()
        if imported.split(".")[0] == "httpx" and not importer.startswith("app.integrations")
    ]
    assert violations == []
