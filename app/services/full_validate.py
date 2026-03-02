from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clients.sms import SmsNotifier
from app.models import Stock, StockMetric, WeeklyBar


def run(session: Session, notifier: SmsNotifier) -> int:
    today = date.today()
    start = today - timedelta(days=365)

    listed_codes = list(
        session.execute(select(Stock.code).where(Stock.status == "listed")).scalars()
    )
    stock_count = len(listed_codes)
    metric_count = session.execute(
        select(func.count())
        .select_from(StockMetric)
        .join(Stock, Stock.code == StockMetric.code)
        .where(Stock.status == "listed")
    ).scalar_one()
    recent_counts = dict(
        session.execute(
            select(WeeklyBar.code, func.count())
            .where(WeeklyBar.week_end_date >= start)
            .group_by(WeeklyBar.code)
        ).all()
    )

    missing_weekly = 0
    underfilled = 0
    for code in listed_codes:
        count = int(recent_counts.get(code, 0))
        if count == 0:
            missing_weekly += 1
            continue
        if count < 52:
            underfilled += 1

    issues = int(max(0, stock_count - metric_count) + missing_weekly)
    status_text = "异常" if issues else "正常"
    notifier.send_text(
        "\n".join(
            [
                "A股周数据全量校验",
                f"日期: {today.isoformat()}",
                f"状态: {status_text}",
                f"股票数: {stock_count}",
                f"WL记录: {metric_count}",
                f"无周线股票: {missing_weekly}",
                f"近52周不足: {underfilled}",
                "提示: 近52周不足通常包含近一年上市的新股。",
            ]
        )
    )
    return issues
