from __future__ import annotations

from datetime import date

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.clients.market_data import MarketDataClient
from app.clients.sms import SmsNotifier
from app.models import AlertEvent, AlertRule, Stock, StockMetric
from app.utils.trading_day import is_trading_day


def run(session: Session, client: MarketDataClient, notifier: SmsNotifier) -> int:
    trade_date = date.today()
    if not is_trading_day(trade_date, client):
        return 0

    rows = session.execute(
        select(StockMetric.code, Stock.name, StockMetric.wl_12m)
        .select_from(StockMetric)
        .outerjoin(Stock, Stock.code == StockMetric.code)
        .outerjoin(
            AlertRule,
            and_(AlertRule.code == StockMetric.code, AlertRule.rule_type == "lte_wl"),
        )
        .where(
            or_(Stock.id.is_(None), Stock.status == "listed"),
            or_(AlertRule.id.is_(None), AlertRule.enabled.is_(True)),
        )
    ).all()
    if not rows:
        return 0

    code_to_row = {code: ((name or code), wl) for code, name, wl in rows}
    prices = client.get_current_prices(code_to_row.keys())

    sent = 0
    for code, (name, wl) in code_to_row.items():
        price = prices.get(code)
        if price is None or price > wl:
            continue

        existed = session.execute(
            select(AlertEvent.id).where(
                AlertEvent.code == code,
                AlertEvent.trade_date == trade_date,
                AlertEvent.rule_type == "lte_wl",
            )
        ).first()
        if existed:
            continue

        payload = {
            "name": name,
            "code": code,
            "price": str(price),
            "wl": str(wl),
            "time": trade_date.isoformat(),
        }
        result = notifier.send(payload)
        event = AlertEvent(
            code=code,
            trade_date=trade_date,
            trigger_price=price,
            wl_12m=wl,
            rule_type="lte_wl",
            sms_status="sent" if result.ok else "failed",
            sms_biz_id=result.biz_id,
            sms_message=(result.code + ": " + result.message)[:255],
        )
        session.add(event)
        sent += 1
    return sent
