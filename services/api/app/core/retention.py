"""Retention job skeleton (plan Section 10.3 item 3; Section 11 item 16; schema design 3).

The plan is built from the database itself: every table with a ``retention_class`` column is
found in the catalog, so a new table cannot be missed. Each class is held while its policy is
still pending legal and ethics review (no ``keep_for_days``, or ``action_after = 'review'``).
Deleting or de-identifying rows is not implemented yet: a class whose policy has real values is
reported as ``action_not_implemented`` and the job exits with an error rather than silently
keeping or removing data. Legal and ethics holds are added with that implementation.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Final, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

Decision = Literal["hold_pending_review", "action_not_implemented"]
_DEFAULT_CLASS: Final = re.compile(r"^'([a-z_]+)'::")


@dataclass(frozen=True, slots=True)
class Policy:
    retention_class: str
    keep_for_days: int | None
    action_after: str
    basis: str


@dataclass(frozen=True, slots=True)
class ClassPlan:
    policy: Policy
    tables: tuple[str, ...]
    decision: Decision


def decide(policy: Policy) -> Decision:
    if policy.keep_for_days is None or policy.action_after == "review":
        return "hold_pending_review"
    return "action_not_implemented"


async def load_policies(connection: AsyncConnection) -> list[Policy]:
    rows = await connection.execute(
        text(
            "SELECT retention_class, keep_for_days, action_after, basis "
            "FROM retention_policies ORDER BY retention_class"
        )
    )
    return [Policy(r.retention_class, r.keep_for_days, r.action_after, r.basis) for r in rows]


async def tables_by_class(connection: AsyncConnection) -> dict[str, tuple[str, ...]]:
    """Map each retention class to the tables whose ``retention_class`` defaults to it."""
    rows = await connection.execute(
        text(
            "SELECT c.relname AS table_name, pg_get_expr(d.adbin, d.adrelid) AS default_expr "
            "FROM pg_attribute a "
            "JOIN pg_class c ON c.oid = a.attrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
            "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') "
            "AND a.attname = 'retention_class' AND NOT a.attisdropped "
            "AND c.relname <> 'retention_policies' ORDER BY c.relname"
        )
    )
    found: defaultdict[str, list[str]] = defaultdict(list)
    for row in rows:
        match = _DEFAULT_CLASS.match(row.default_expr or "")
        found[match.group(1) if match else "unspecified"].append(row.table_name)
    return {name: tuple(tables) for name, tables in found.items()}


async def build_plan(connection: AsyncConnection) -> list[ClassPlan]:
    policies = await load_policies(connection)
    tables = await tables_by_class(connection)
    known = {policy.retention_class for policy in policies}
    unknown = sorted(set(tables) - known)
    if unknown:
        raise ValueError(f"tables use retention classes without a policy: {unknown}")
    return [
        ClassPlan(policy, tables.get(policy.retention_class, ()), decide(policy))
        for policy in policies
    ]
