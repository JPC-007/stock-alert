from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AlertEvent, JobRun, Stock, StockMetric


def build_reply(session: Session, text: str) -> str:
    msg = text.strip()
    low = msg.lower()

    if not msg:
        return "发送 帮助 查看可用指令。"

    if low in {"help", "h", "帮助", "菜单"}:
        return (
            "可用指令:\n"
            "1. 帮助\n"
            "2. 状态\n"
            "3. 最近告警\n"
            "4. WL 代码  (例: WL 600000.SH)\n"
            "5. ping"
        )

    if low == "ping":
        return "pong"

    if low in {"状态", "status"}:
        stock_count = session.execute(select(func.count()).select_from(Stock)).scalar_one()
        metric_count = session.execute(select(func.count()).select_from(StockMetric)).scalar_one()
        today_alerts = session.execute(
            select(func.count()).select_from(AlertEvent).where(AlertEvent.trade_date == date.today())
        ).scalar_one()
        latest_job = session.execute(
            select(JobRun).order_by(JobRun.start_time.desc()).limit(1)
        ).scalar_one_or_none()
        latest_job_text = "无"
        if latest_job is not None:
            latest_job_text = f"{latest_job.job_name}/{latest_job.status}"
        return (
            "系统状态:\n"
            f"股票数: {stock_count}\n"
            f"WL记录: {metric_count}\n"
            f"今日日内告警: {today_alerts}\n"
            f"最近任务: {latest_job_text}"
        )

    if low in {"最近告警", "告警", "alerts"}:
        rows = session.execute(
            select(AlertEvent)
            .order_by(AlertEvent.created_at.desc())
            .limit(5)
        ).scalars()
        items = list(rows)
        if not items:
            return "最近没有告警记录。"
        lines = ["最近5条告警:"]
        for item in items:
            lines.append(
                f"{item.trade_date} {item.code} 触发价={item.trigger_price} WL={item.wl_12m}"
            )
        return "\n".join(lines)

    if low.startswith("wl "):
        code = msg[3:].strip().upper()
        if not code:
            return "用法: WL 600000.SH"
        row = session.execute(
            select(Stock.name, StockMetric.wl_12m, StockMetric.wl_asof_date)
            .join(StockMetric, Stock.code == StockMetric.code)
            .where(Stock.code == code)
        ).first()
        if row is None:
            return f"未找到 {code} 的WL数据。"
        name, wl_12m, wl_asof_date = row
        return f"{name}({code})\nWL={wl_12m}\n更新日={wl_asof_date}"

    return (
        "我已收到你的消息。\n"
        "当前支持指令: 帮助 / 状态 / 最近告警 / WL 代码 / ping"
    )
