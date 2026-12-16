"""Public prices only. No research content leaves the machine."""

from datetime import datetime, timedelta, timezone, date
import json
import math
from threading import Lock
from urllib.request import Request, urlopen

from lxml import html


def sources(now):
    local = now.astimezone(timezone(timedelta(hours=8)))
    end = local.date() - timedelta(days=int(local.hour < 16))
    return {
        "au": f"https://www.sge.com.cn/sjzx/quotation_daily_new?start_date={end-timedelta(days=14)}&end_date={end}",
        "xau": "https://api.gold-api.com/price/XAU",
        "fx": "https://api.frankfurter.dev/v1/latest?base=USD&symbols=CNY",
    }


def parse(key, raw):
    if key == "au":
        headers = [
            "".join(n.itertext()).strip()
            for n in html.fromstring(raw.decode()).xpath("//th")
        ]
        i = headers.index("收盘价")
        quotes = {}
        for tr in html.fromstring(raw.decode()).xpath("//tr[td]"):
            cells = [n.text_content().strip() for n in tr.xpath("./td")]
            if len(cells) > i and cells[1] == "Au99.99" and cells[i] != "-":
                quotes[date.fromisoformat(cells[0])] = float(cells[i].replace(",", ""))
        stamp = max(quotes)
        price = quotes[stamp]
    else:
        data = json.loads(raw)
        if key == "fx" and data["base"] == "USD":
            stamp, price = date.fromisoformat(data["date"]), data["rates"]["CNY"]
        elif key == "xau" and data["symbol"] == "XAU" and data["currency"] == "USD":
            stamp, price = (
                datetime.fromisoformat(data["updatedAt"].replace("Z", "+00:00")),
                data["price"],
            )
        else:
            raise ValueError("Unexpected quote")
    if not math.isfinite(price) or price <= 0:
        raise ValueError("Invalid price")
    return dict(stamp=stamp.isoformat(), price=price)


locks = {name: Lock() for name in ("au", "xau", "fx")}


def quote(folder, key, refresh=False):
    with locks[key]:
        now = datetime.now(timezone.utc)
        url = sources(now)[key]
        path = folder / f"{key}.json"
        cached = json.loads(path.read_text()) if path.exists() else {}
        age = now.timestamp() - cached.get("time", 0)
        if age < (60 if refresh else 900):
            return cached
        try:
            with urlopen(
                Request(url, headers={"User-Agent": "ConsumerIntelligenceStudio/1.5"}),
                timeout=10,
            ) as response:
                result = parse(key, response.read(3_000_000))
            if result["stamp"] < cached.get("stamp", ""):
                raise ValueError("Older response")
        except (ValueError, OSError, KeyError, TypeError, IndexError):
            return {**cached, "offline": True}
        value = dict(**result, url=url, time=now.timestamp())
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(value))
        temp.replace(path)
        return value
