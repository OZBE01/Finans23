"""
Finans23 — günlük piyasa verisi toplayıcı (GitHub Actions'ta çalışır).

Kaynaklar:
  - TEFAS  : fon fiyatları (YKT, YLB, AFT, YAY)            → resmî fon fiyatı, günlük
  - TCMB   : USD/TRY, EUR/TRY gösterge döviz satış kuru     → resmî, günlük
  - Yahoo  : BIST hisse/endeks kapanışları, COMEX altın      → resmî DEĞİL, gecikmeli

Kural: Bir kaynak hata verirse uydurma değer yazılmaz. O kalemin bir önceki
başarılı değeri kendi (eski) tarihiyle korunur; uygulama tarih eskiyse
"Veri yok" gösterir. Hata mesajı prices.json içindeki "errors" alanına yazılır.

Yalnızca Python standart kütüphanesi kullanır.
"""
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prices.json")
TR = timezone(timedelta(hours=3))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"

TEFAS_FUNDS = ["YKT", "YLB", "AFT", "YAY"]
YAHOO = {
    "BIST:BIMAS": ("BIMAS.IS", "BİM Birleşik Mağazalar"),
    "BIST:KCHOL": ("KCHOL.IS", "Koç Holding"),
    "BIST:THYAO": ("THYAO.IS", "Türk Hava Yolları"),
    "BIST:PGSUS": ("PGSUS.IS", "Pegasus"),
    "BIST:ASELS": ("ASELS.IS", "Aselsan"),
    "BIST:XU100": ("XU100.IS", "BIST 100 endeksi"),
    "BIST:XU050": ("XU050.IS", "BIST 50 endeksi"),
    "BIST:GLDTR": ("GLDTR.IS", "GLDTR"),
    "GLOBAL:GOLD_OZ": ("GC=F", "Ons altın (COMEX vadeli, USD)"),
}
YAHOO_SRC = "Yahoo Finance (gecikmeli, resmî değil)"
OZ_GRAM = 31.1034768


# Uygulamanın Gist'e yazdığı kod listesi (finans23-tickers.json): yeni eklenen hisse/fonlar da çekilir.
# Gist kimliği koda yazılmaz; GitHub Actions Secrets'taki F23_GIST_ID'den okunur. Tanımlı değilse yalnızca sabit liste çekilir.
TICKER_FILE = "finans23-tickers.json"
MAX_EXTRA = 30


def extra_tickers():
    gid = os.environ.get("F23_GIST_ID", "").strip()
    if not gid:
        return [], [], None
    if not re.fullmatch(r"[0-9a-fA-F]{20,40}", gid):
        return [], [], "F23_GIST_ID biçimi geçersiz"
    g = json.loads(http(f"https://api.github.com/gists/{gid}", headers={"Accept": "application/vnd.github+json"}))
    f = (g.get("files") or {}).get(TICKER_FILE)
    if not f:
        return [], [], f"Gist'te {TICKER_FILE} yok (uygulama bir kez eşitlenince oluşur)"
    j = json.loads(http(f["raw_url"]) if f.get("truncated") else f["content"])
    bist = [c for c in j.get("bist", []) if isinstance(c, str) and re.fullmatch(r"[A-Z0-9]{3,6}", c)][:MAX_EXTRA]
    tefas = [c for c in j.get("tefas", []) if isinstance(c, str) and re.fullmatch(r"[A-Z0-9]{3}", c)][:MAX_EXTRA]
    return bist, tefas, None


def http(url, data=None, headers=None, timeout=30):
    h = {"User-Agent": UA, "Accept": "*/*"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def with_retry(fn, *args, tries=4, waits=(3, 8, 15)):
    """TEFAS ara sıra bağlantıyı yanıtsız kapatıyor; birkaç kez bekleyip yeniden dener."""
    last = None
    for i in range(tries):
        try:
            return fn(*args)
        except Exception as e:  # noqa: BLE001
            last = e
            if i < tries - 1:
                time.sleep(waits[min(i, len(waits) - 1)])
    raise last


def fetch_tefas(code):
    body = json.dumps({"fonKodu": code, "dil": "TR", "periyod": 1}).encode()
    raw = http(
        "https://www.tefas.gov.tr/api/funds/fonFiyatBilgiGetir",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/plain, */*",
            "Origin": "https://www.tefas.gov.tr",
            "Referer": f"https://www.tefas.gov.tr/tr/fon-detayli-analiz/{code}",
        },
        timeout=20,
    )
    try:
        j = json.loads(raw)
    except ValueError:
        raise RuntimeError("TEFAS JSON yerine başka içerik döndü (bot koruması olabilir)")
    rows = [r for r in (j.get("resultList") or []) if r.get("fiyat") and r.get("tarih")]
    if not rows:
        raise RuntimeError(f"TEFAS boş yanıt: {j.get('errorMessage')}")
    last = max(rows, key=lambda r: r["tarih"])
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", last["tarih"]):
        raise RuntimeError(f"Beklenmeyen tarih biçimi: {last['tarih']}")
    return {"value": float(last["fiyat"]), "date": last["tarih"], "source": "TEFAS", "name": last.get("fonUnvan", code)}


def fetch_tcmb():
    raw = http("https://www.tcmb.gov.tr/kurlar/today.xml").decode("utf-8", "replace")
    m = re.search(r'<Tarih_Date[^>]*Date="(\d{2})/(\d{2})/(\d{4})"', raw)
    if not m:
        raise RuntimeError("TCMB tarih okunamadı")
    date = f"{m.group(3)}-{m.group(1)}-{m.group(2)}"
    out = {}
    for code, name in (("USD", "USD/TRY"), ("EUR", "EUR/TRY")):
        block = re.search(rf'<Currency[^>]*CurrencyCode="{code}".*?</Currency>', raw, re.S)
        sell = re.search(r"<ForexSelling>([\d.]+)</ForexSelling>", block.group(0)) if block else None
        if not sell:
            raise RuntimeError(f"TCMB {code} kuru okunamadı")
        out[f"TCMB:{code}"] = {"value": float(sell.group(1)), "date": date, "source": "TCMB gösterge döviz satış kuru", "name": name}
    return out


def fetch_yahoo(symbol):
    raw = http(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=5d&interval=1d")
    res = (json.loads(raw).get("chart") or {}).get("result")
    if not res:
        raise RuntimeError("Yahoo boş yanıt")
    meta = res[0]["meta"]
    price, ts = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    if price is None or ts is None:
        raise RuntimeError("Yahoo fiyat/tarih yok")
    tz = timezone(timedelta(seconds=meta.get("gmtoffset", 10800)))
    return float(price), datetime.fromtimestamp(ts, tz).date().isoformat(), meta.get("currency"), meta.get("longName") or meta.get("shortName")


def main():
    try:
        with open(OUT, encoding="utf-8") as f:
            _old = json.load(f)
            prev, prev_cal = _old.get("items", {}), _old.get("calendar")
            prev_tk = _old.get("tickers") or {}
    except (OSError, ValueError):
        prev, prev_cal, prev_tk = {}, None, {}

    items, errors = {}, {}
    funds, yahoo = list(TEFAS_FUNDS), dict(YAHOO)
    try:
        xb, xt, why = extra_tickers()
        if why:
            errors["HISSE_LISTESI"] = why
    except Exception as e:  # noqa: BLE001  (ör. GitHub API sınırı) → önceki başarılı liste kullanılır
        xb, xt = prev_tk.get("bist", []), prev_tk.get("tefas", [])
        errors["HISSE_LISTESI"] = f"Kod listesi okunamadı ({type(e).__name__}); önceki liste kullanıldı"
    funds += [c for c in xt if c not in funds]
    for c in xb:
        yahoo.setdefault(f"BIST:{c}", (f"{c}.IS", None))

    def keep_prev(key, err):
        errors[key] = str(err)[:200]
        if key in prev:
            items[key] = prev[key]

    # TEFAS bazen GitHub sunucularına hiç yanıt vermiyor (zaman aşımı). Uzun bekleyip 10 dakikalık
    # iş sınırına takılmamak için: ilk fon tamamen düşerse kalanlar tek denemeyle geçilir; düşenler
    # diğer kaynaklar çekildikten sonra (birkaç dakika geçmiş olur) bir tur daha denenir.
    tefas_down = False
    for n, code in enumerate(funds):
        key = f"TEFAS:{code}"
        if n:
            time.sleep(2)  # istekleri art arda yığmamak için
        try:
            items[key] = with_retry(fetch_tefas, code, tries=1 if tefas_down else 3, waits=(5, 15))
        except Exception as e:  # noqa: BLE001
            keep_prev(key, e)
            tefas_down = tefas_down or "timed out" in str(e) or isinstance(e, TimeoutError)

    try:
        items.update(with_retry(fetch_tcmb, tries=2))
    except Exception as e:  # noqa: BLE001
        for k in ("TCMB:USD", "TCMB:EUR"):
            keep_prev(k, e)

    for key, (sym, name) in yahoo.items():
        try:
            v, d, cur, long_name = fetch_yahoo(sym)
            items[key] = {"value": v, "date": d, "source": YAHOO_SRC, "name": name or long_name or key[5:], "currency": cur}
        except Exception as e:  # noqa: BLE001
            keep_prev(key, e)

    # TEFAS ikinci tur: ilk turda düşen fonlar bir kez daha denenir.
    retry = [c for c in funds if f"TEFAS:{c}" in errors]
    if retry:
        time.sleep(20)
        still_down = False
        for code in retry:
            key = f"TEFAS:{code}"
            try:
                items[key] = with_retry(fetch_tefas, code, tries=1 if still_down else 2, waits=(10,))
                errors.pop(key, None)
            except Exception as e:  # noqa: BLE001
                errors[key] = str(e)[:200]
                still_down = still_down or "timed out" in str(e) or isinstance(e, TimeoutError)

    # Gram altın: yalnızca iki girdi de AYNI gün içinse hesaplanır, yoksa yazılmaz.
    oz, usd = items.get("GLOBAL:GOLD_OZ"), items.get("TCMB:USD")
    if oz and usd and oz["date"] == usd["date"]:
        items["CALC:GRAM_GOLD"] = {
            "value": round(oz["value"] * usd["value"] / OZ_GRAM, 2),
            "date": oz["date"],
            "source": "Hesaplanmış: ons (COMEX vadeli) × USD/TRY ÷ 31,1035 — banka/kuyumcu fiyatından farklıdır",
            "name": "Gram altın (TL, yaklaşık)",
        }
    else:   # yeni değer hesaplanamazsa önceki hesaplanmış değer kendi tarihiyle korunur (sabah çekimleri)
        keep_prev("CALC:GRAM_GOLD", "Ons ve USD/TRY aynı güne ait değil; yeni değer hesaplanmadı")

    # Resmî ekonomik takvim (TÜİK, TCMB, BEA, Fed, BLS). Bir kaynak başarısızsa o kaynağın
    # önceki çekimdeki, tarihi henüz geçmemiş olayları korunur (uydurma olay eklenmez).
    calendar = None
    try:
        import fetch_calendar
        calendar = fetch_calendar.collect()
        failed = [k for k, v in calendar["sources"].items() if v != "ok"]
        if failed and prev_cal:
            today_s = datetime.now(TR).date().isoformat()
            keep = [e for e in prev_cal.get("events", []) if e.get("source") in failed and e.get("date", "") >= today_s]
            calendar["events"] = sorted(calendar["events"] + keep, key=lambda e: (e["date"], e.get("time") or "99"))
        if prev_cal:   # bu çekimde alınamayan açıklanmış değerler önceki çekimden (kendi dönem/tarih etiketiyle) korunur
            for k, v in (prev_cal.get("latest") or {}).items():
                if not k.endswith("_NOTE"):   # açıklama notları her çekimde yeniden üretilir; eskisi taşınmaz
                    calendar["latest"].setdefault(k, v)
        for k in failed:
            errors["TAKVIM:" + k] = calendar["sources"][k]
        with open(os.path.join(os.path.dirname(OUT), "takvim.ics"), "w", encoding="utf-8", newline="") as f:
            f.write(fetch_calendar.ics(calendar))
    except Exception as e:  # noqa: BLE001
        errors["TAKVIM"] = f"{type(e).__name__}: {str(e)[:150]}"
        calendar = prev_cal

    out = {
        "app": "Finans23",
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generatedAtTR": datetime.now(TR).strftime("%d.%m.%Y %H:%M"),
        "items": dict(sorted(items.items())),
        "errors": errors,
        "tickers": {"bist": xb, "tefas": xt},
        "calendar": calendar,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print(f"{len(items)} kalem yazıldı, {len(errors)} hata")
    for k, v in errors.items():
        print(f"  HATA {k}: {v}")
    # TEFAS'ın tamamı başarısızsa iş akışı kırmızı görünsün (fark edilsin diye).
    if all(f"TEFAS:{c}" in errors for c in TEFAS_FUNDS):
        sys.exit(1)


if __name__ == "__main__":
    main()
