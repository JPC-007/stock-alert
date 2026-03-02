from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.market_data import MarketDataClient
from app.models import Stock, WeeklyBar


def run(session: Session, client: MarketDataClient, limit_weeks: int = 60) -> int:
    if hasattr(client, "list_weekly_trade_dates") and hasattr(client, "get_weekly_bars_by_trade_date"):
        return _run_batch_by_trade_date(session, client, limit_weeks)

    codes = [x for x in session.execute(select(Stock.code)).scalars()]
    processed = 0
    for code in codes:
        bars = client.get_weekly_bars(code, limit_weeks=limit_weeks)
        if not bars:
            continue
        exist_dates = {
            x
            for x in session.execute(
                select(WeeklyBar.week_end_date).where(WeeklyBar.code == code)
            ).scalars()
        }
        for bar in bars:
            if bar.week_end_date in exist_dates:
                continue
            session.add(
                WeeklyBar(
                    code=bar.code,
                    week_end_date=bar.week_end_date,
                    low=bar.low,
                    source=bar.source,
                )
            )
            processed += 1
    return processed


def _run_batch_by_trade_date(session: Session, client: MarketDataClient, limit_weeks: int) -> int:
    trade_dates = client.list_weekly_trade_dates(limit_weeks=limit_weeks)
    processed = 0
    for trade_day in trade_dates:
        existing_codes = {
            x
            for x in session.execute(
                select(WeeklyBar.code).where(WeeklyBar.week_end_date == trade_day)
            ).scalars()
        }
        bars = client.get_weekly_bars_by_trade_date(trade_day)
        if not bars:
            continue
        new_rows: list[WeeklyBar] = []
        for bar in bars:
            if bar.code in existing_codes:
                continue
            new_rows.append(
                WeeklyBar(
                    code=bar.code,
                    week_end_date=bar.week_end_date,
                    low=bar.low,
                    source=bar.source,
                )
            )
        if new_rows:
            session.bulk_save_objects(new_rows)
            processed += len(new_rows)
    return processed
