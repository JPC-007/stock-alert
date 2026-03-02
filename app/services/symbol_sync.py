from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.market_data import MarketDataClient
from app.models import AlertRule, Stock


def run(session: Session, client: MarketDataClient) -> int:
    stocks = client.list_stocks()
    if not stocks:
        return 0

    codes = [s.code for s in stocks]
    existing = {
        row.code: row
        for row in session.execute(select(Stock).where(Stock.code.in_(codes))).scalars()
    }
    existing_rules = {
        code for code in session.execute(select(AlertRule.code).where(AlertRule.code.in_(codes))).scalars()
    }
    count = 0
    for item in stocks:
        row = existing.get(item.code)
        if row is None:
            session.add(
                Stock(
                    code=item.code,
                    name=item.name,
                    market=item.market,
                    board=item.board,
                    status=item.status,
                )
            )
            if item.code not in existing_rules:
                session.add(AlertRule(code=item.code, enabled=True, rule_type="lte_wl"))
                existing_rules.add(item.code)
        else:
            row.name = item.name
            row.market = item.market
            row.board = item.board
            row.status = item.status
            session.add(row)
            if item.code not in existing_rules:
                session.add(AlertRule(code=item.code, enabled=True, rule_type="lte_wl"))
                existing_rules.add(item.code)
        count += 1

    stale_rows = session.execute(select(Stock).where(~Stock.code.in_(codes))).scalars()
    for row in stale_rows:
        if row.status != "inactive":
            row.status = "inactive"
            session.add(row)

    stale_rules = session.execute(
        select(AlertRule).where(~AlertRule.code.in_(codes), AlertRule.rule_type == "lte_wl")
    ).scalars()
    for rule in stale_rules:
        if rule.enabled:
            rule.enabled = False
            session.add(rule)
    return count
