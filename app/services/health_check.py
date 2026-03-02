from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clients.sms import SmsNotifier
from app.models import AlertEvent, JobRun, Stock, StockMetric


def run(session: Session, notifier: SmsNotifier) -> int:
    today = date.today()
    stock_count = session.execute(
        select(func.count()).select_from(Stock).where(Stock.status == "listed")
    ).scalar_one()
    metric_count = session.execute(select(func.count()).select_from(StockMetric)).scalar_one()
    missing_metrics = session.execute(
        select(func.count())
        .select_from(Stock)
        .outerjoin(StockMetric, StockMetric.code == Stock.code)
        .where(Stock.status == "listed", StockMetric.id.is_(None))
    ).scalar_one()
    today_alerts = session.execute(
        select(func.count()).select_from(AlertEvent).where(AlertEvent.trade_date == today)
    ).scalar_one()
    failed_sends = session.execute(
        select(func.count())
        .select_from(AlertEvent)
        .where(AlertEvent.trade_date == today, AlertEvent.sms_status != "sent")
    ).scalar_one()
    failed_jobs_today = session.execute(
        select(func.count())
        .select_from(JobRun)
        .where(
            func.date(JobRun.start_time) == today,
            JobRun.status == "failed",
        )
    ).scalar_one()

    issues = int(missing_metrics + failed_sends + failed_jobs_today)
    status_text = "异常" if issues else "正常"
    notifier.send_text(
        "\n".join(
            [
                "A股服务健康检查",
                f"日期: {today.isoformat()}",
                f"状态: {status_text}",
                f"股票数: {stock_count}",
                f"WL记录: {metric_count}",
                f"缺失WL: {missing_metrics}",
                f"今日日内告警: {today_alerts}",
                f"发送失败: {failed_sends}",
                f"今日失败任务: {failed_jobs_today}",
            ]
        )
    )
    return issues
