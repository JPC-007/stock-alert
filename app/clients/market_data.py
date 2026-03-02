from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import time
import json
import os
from datetime import date, datetime, timedelta
from decimal import Decimal

import requests

from app.config import get_settings


@dataclass
class StockInfo:
    code: str
    name: str
    market: str
    board: str
    status: str


@dataclass
class WeeklyBarDTO:
    code: str
    week_end_date: date
    low: Decimal
    source: str


class MarketDataClient:
    def list_stocks(self) -> list[StockInfo]:
        raise NotImplementedError

    def get_weekly_bars(self, code: str, limit_weeks: int = 60) -> list[WeeklyBarDTO]:
        raise NotImplementedError

    def get_current_prices(self, codes: Iterable[str]) -> dict[str, Decimal]:
        raise NotImplementedError

    def is_trading_day(self, day: date) -> bool:
        return day.weekday() < 5


class MockMarketDataClient(MarketDataClient):
    """Default local client for scaffold verification."""

    def list_stocks(self) -> list[StockInfo]:
        return [
            StockInfo(code="600000.SH", name="浦发银行", market="SH", board="main", status="listed"),
            StockInfo(code="000001.SZ", name="平安银行", market="SZ", board="main", status="listed"),
        ]

    def get_weekly_bars(self, code: str, limit_weeks: int = 60) -> list[WeeklyBarDTO]:
        today = date.today()
        base = Decimal("8.00") if code.startswith("600") else Decimal("10.00")
        bars: list[WeeklyBarDTO] = []
        for i in range(min(limit_weeks, 60)):
            bars.append(
                WeeklyBarDTO(
                    code=code,
                    week_end_date=date.fromordinal(today.toordinal() - (i + 1) * 7),
                    low=base + Decimal(i % 7) / Decimal("10"),
                    source="mock",
                )
            )
        return bars

    def get_current_prices(self, codes: Iterable[str]) -> dict[str, Decimal]:
        out: dict[str, Decimal] = {}
        for code in codes:
            out[code] = Decimal("8.00") if code.startswith("600") else Decimal("10.00")
        return out

    def is_trading_day(self, day: date) -> bool:
        return day.weekday() < 5


class TushareMarketDataClient(MarketDataClient):
    def __init__(self) -> None:
        self.settings = get_settings()
        if not self.settings.tushare_token:
            raise RuntimeError("TUSHARE_TOKEN is required")

        try:
            import tushare as ts
        except Exception as exc:
            raise RuntimeError(f"failed to import tushare: {exc}") from exc

        self._ts = ts
        self._ts.set_token(self.settings.tushare_token)
        self._pro = self._ts.pro_api(self.settings.tushare_token)

    def list_stocks(self) -> list[StockInfo]:
        cache_file = self._stock_cache_file()
        if os.path.exists(cache_file):
            age = datetime.now().timestamp() - os.path.getmtime(cache_file)
            if age < 3600:
                return self._load_stock_cache(cache_file)

        stock_basic_error: Exception | None = None
        try:
            df = self._pro.stock_basic(
                exchange="",
                list_status="L",
                fields="ts_code,name,market,exchange,list_status",
            )
        except Exception as exc:
            stock_basic_error = exc
            df = None

        if df is not None and not df.empty:
            out = self._normalize_stocks(df.to_dict("records"))
            self._save_stock_cache(cache_file, out)
            return out

        if os.path.exists(cache_file):
            return self._load_stock_cache(cache_file)

        out = self._list_stocks_from_realtime_list()
        if out:
            self._save_stock_cache(cache_file, out)
            return out
        if stock_basic_error is not None:
            raise stock_basic_error
        return []

    def get_weekly_bars(self, code: str, limit_weeks: int = 60) -> list[WeeklyBarDTO]:
        start = (date.today() - timedelta(days=550)).strftime("%Y%m%d")
        end = date.today().strftime("%Y%m%d")
        df = self._pro.weekly(
            ts_code=code,
            start_date=start,
            end_date=end,
            fields="ts_code,trade_date,low",
        )
        if df is None or df.empty:
            return []

        df = df.sort_values("trade_date", ascending=False).head(limit_weeks)
        out: list[WeeklyBarDTO] = []
        for row in df.to_dict("records"):
            trade_date = str(row.get("trade_date") or "").strip()
            low = row.get("low")
            if not trade_date or low in (None, ""):
                continue
            out.append(
                WeeklyBarDTO(
                    code=str(row.get("ts_code") or code).strip().upper(),
                    week_end_date=datetime.strptime(trade_date, "%Y%m%d").date(),
                    low=Decimal(str(low)),
                    source="tushare",
                )
            )
        return out

    def list_weekly_trade_dates(self, limit_weeks: int = 60) -> list[date]:
        df = self._pro.weekly(
            ts_code="000001.SZ",
            start_date=(date.today() - timedelta(days=550)).strftime("%Y%m%d"),
            end_date=date.today().strftime("%Y%m%d"),
            fields="trade_date",
        )
        if df is None or df.empty:
            return []

        out: list[date] = []
        seen: set[str] = set()
        for trade_date in df["trade_date"].tolist():
            text = str(trade_date or "").strip()
            if not text or text in seen:
                continue
            seen.add(text)
            out.append(datetime.strptime(text, "%Y%m%d").date())
            if len(out) >= limit_weeks:
                break
        return out

    def get_weekly_bars_by_trade_date(self, trade_day: date) -> list[WeeklyBarDTO]:
        df = self._pro.weekly(
            trade_date=trade_day.strftime("%Y%m%d"),
            fields="ts_code,trade_date,low",
        )
        if df is None or df.empty:
            return []

        out: list[WeeklyBarDTO] = []
        for row in df.to_dict("records"):
            code = str(row.get("ts_code") or "").strip().upper()
            if self._infer_board_from_code(code) is None:
                continue
            low = row.get("low")
            trade_date = str(row.get("trade_date") or "").strip()
            if not trade_date or low in (None, ""):
                continue
            out.append(
                WeeklyBarDTO(
                    code=code,
                    week_end_date=datetime.strptime(trade_date, "%Y%m%d").date(),
                    low=Decimal(str(low)),
                    source="tushare",
                )
            )
        return out

    def get_current_prices(self, codes: Iterable[str]) -> dict[str, Decimal]:
        items = [code.strip().upper() for code in codes if code and code.strip()]
        if not items:
            return {}

        batch_size = max(1, self.settings.tushare_quote_batch_size)
        quote_source = self.settings.tushare_quote_source or "dc"
        out: dict[str, Decimal] = {}
        for start in range(0, len(items), batch_size):
            batch = items[start : start + batch_size]
            try:
                df = self._ts.realtime_quote(ts_code=",".join(batch), src=quote_source)
            except Exception:
                df = None
            out.update(self._extract_price_map(df))

        missing = [code for code in items if code not in out]
        if missing:
            out.update(self._latest_daily_closes(missing))
        return out

    def is_trading_day(self, day: date) -> bool:
        key = day.isoformat()
        cache_file = self._trade_calendar_cache_file()
        cache = self._load_trade_calendar_cache(cache_file)
        if key not in cache:
            start = (day - timedelta(days=40)).strftime("%Y%m%d")
            end = (day + timedelta(days=40)).strftime("%Y%m%d")
            try:
                df = self._pro.trade_cal(
                    exchange="",
                    start_date=start,
                    end_date=end,
                    fields="cal_date,is_open",
                )
            except Exception:
                return self._calendar_fallback_is_trading_day(day)
            if df is None or df.empty:
                return self._calendar_fallback_is_trading_day(day)
            for row in df.to_dict("records"):
                cal_date = str(row.get("cal_date") or "").strip()
                if not cal_date:
                    continue
                iso_day = datetime.strptime(cal_date, "%Y%m%d").date().isoformat()
                cache[iso_day] = str(row.get("is_open") or "0").strip() == "1"
            self._save_trade_calendar_cache(cache_file, cache)
        return bool(cache.get(key, self._calendar_fallback_is_trading_day(day)))

    @staticmethod
    def _map_board(market: object) -> str | None:
        text = str(market or "").strip()
        mapping = {
            "主板": "main",
            "中小板": "main",
            "创业板": "gem",
        }
        return mapping.get(text)

    @staticmethod
    def _extract_price_map(df: object) -> dict[str, Decimal]:
        if df is None or getattr(df, "empty", True):
            return {}

        out: dict[str, Decimal] = {}
        for row in df.to_dict("records"):
            code = str(row.get("TS_CODE") or "").strip().upper()
            if not code:
                continue
            price = row.get("PRICE")
            if price in (None, "", 0, "0"):
                price = row.get("CLOSE")
            if price in (None, ""):
                continue
            out[code] = Decimal(str(price))
        return out

    def _latest_daily_closes(self, codes: list[str]) -> dict[str, Decimal]:
        remain = set(codes)
        out: dict[str, Decimal] = {}
        for offset in range(0, 8):
            trade_date = (date.today() - timedelta(days=offset)).strftime("%Y%m%d")
            try:
                df = self._pro.daily(trade_date=trade_date, fields="ts_code,close")
            except Exception:
                continue
            if df is None or df.empty:
                continue
            for row in df.to_dict("records"):
                code = str(row.get("ts_code") or "").strip().upper()
                if code not in remain:
                    continue
                close = row.get("close")
                if close in (None, ""):
                    continue
                out[code] = Decimal(str(close))
                remain.discard(code)
            if not remain:
                break
        return out

    def _stock_cache_file(self) -> str:
        os.makedirs(self.settings.log_dir, exist_ok=True)
        return os.path.join(self.settings.log_dir, "stock_basic_cache.json")

    def _trade_calendar_cache_file(self) -> str:
        os.makedirs(self.settings.log_dir, exist_ok=True)
        return os.path.join(self.settings.log_dir, "trade_cal_cache.json")

    def _load_stock_cache(self, path: str) -> list[StockInfo]:
        with open(path, "r", encoding="utf-8") as fh:
            rows = json.load(fh)
        return [
            StockInfo(
                code=str(row["code"]),
                name=str(row["name"]),
                market=str(row["market"]),
                board=str(row["board"]),
                status=str(row["status"]),
            )
            for row in rows
        ]

    def _save_stock_cache(self, path: str, stocks: list[StockInfo]) -> None:
        payload = [
            {
                "code": item.code,
                "name": item.name,
                "market": item.market,
                "board": item.board,
                "status": item.status,
            }
            for item in stocks
        ]
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)

    def _load_trade_calendar_cache(self, path: str) -> dict[str, bool]:
        if not os.path.exists(path):
            return {}
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        return {str(key): bool(value) for key, value in raw.items()}

    def _save_trade_calendar_cache(self, path: str, cache: dict[str, bool]) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cache, fh, ensure_ascii=False, sort_keys=True)

    def _normalize_stocks(self, rows: list[dict]) -> list[StockInfo]:
        out: list[StockInfo] = []
        for row in rows:
            board = self._map_board(row.get("market"))
            if board is None:
                continue
            code = str(row.get("ts_code") or "").strip().upper()
            if not code:
                continue
            out.append(
                StockInfo(
                    code=code,
                    name=str(row.get("name") or "").strip(),
                    market=str(row.get("exchange") or "").strip().upper(),
                    board=board,
                    status="listed" if str(row.get("list_status") or "").upper() == "L" else "unknown",
                )
            )
        return out

    def _list_stocks_from_realtime_list(self) -> list[StockInfo]:
        try:
            from tushare.util.format_stock_code import format_stock_code
        except Exception:
            return []

        rows: list[dict[str, str]] = []
        url = "http://82.push2.eastmoney.com/api/qt/clist/get"
        base_params = {
            "pz": "200",
            "po": "1",
            "np": "1",
            "ut": "bd1d9ddb04089700cf9c27f6f7426281",
            "fltt": "2",
            "invt": "2",
            "fid": "f3",
            "fs": "m:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23,m:0 t:81 s:2048",
            "fields": "f12,f14",
            "_": "1623833739532",
        }
        out: list[StockInfo] = []
        for page in range(1, 40):
            params = dict(base_params)
            params["pn"] = str(page)
            try:
                resp = requests.get(url, params=params, timeout=10)
                resp.raise_for_status()
                payload = resp.json()
            except Exception:
                break

            diff = ((payload.get("data") or {}).get("diff")) or []
            if not diff:
                break
            rows.extend(diff)
            time.sleep(0.15)

        for row in rows:
            symbol = str(row.get("f12") or "").strip()
            if not symbol:
                continue
            code = str(format_stock_code(symbol)).strip().upper()
            board = self._infer_board_from_code(code)
            if board is None:
                continue
            out.append(
                StockInfo(
                    code=code,
                    name=str(row.get("f14") or "").strip(),
                    market=code.split(".")[-1],
                    board=board,
                    status="listed",
                )
            )
        return out

    @staticmethod
    def _infer_board_from_code(code: str) -> str | None:
        symbol, _, exchange = code.partition(".")
        if exchange == "SH":
            if symbol.startswith(("600", "601", "603", "605")):
                return "main"
            return None
        if exchange == "SZ":
            if symbol.startswith(("000", "001", "002", "003")):
                return "main"
            if symbol.startswith(("300", "301", "302")):
                return "gem"
            return None
        return None

    @staticmethod
    def _calendar_fallback_is_trading_day(day: date) -> bool:
        if day.weekday() >= 5:
            return False
        try:
            from chinese_calendar import is_workday
        except Exception:
            return True
        return bool(is_workday(day))
