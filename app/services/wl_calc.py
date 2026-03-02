from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import StockMetric, WeeklyBar


def run(session: Session) -> int:
    start = date.today() - timedelta(days=365)
    rows = session.execute(
        select(WeeklyBar.code, func.min(WeeklyBar.low).label("wl")).where(
            WeeklyBar.week_end_date >= start
        ).group_by(WeeklyBar.code)
    ).all()

    processed = 0
    for code, wl in rows:
        metric = session.execute(select(StockMetric).where(StockMetric.code == code)).scalar_one_or_none()
        if metric is None:
            metric = StockMetric(code=code, wl_12m=wl, wl_asof_date=date.today())
        else:
            metric.wl_12m = wl
            metric.wl_asof_date = date.today()
        session.add(metric)
        processed += 1
    return processed
