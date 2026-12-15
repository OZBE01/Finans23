"""
Finans23 — resmî ekonomik takvim toplayıcı (fetch_prices.py tarafından çağrılır).

Kaynaklar (hepsi resmî ve ücretsiz):
  - TÜİK ulusal veri yayımlama takvimi : TÜFE, ÜFE, GSYİH, işgücü, dış ticaret, ödemeler dengesi
  - TCMB takvim sayfası                : PPK faiz kararı ve Enflasyon Raporu tarihleri
  - BEA takvimi (ICS)                  : ABD GSYİH, Kişisel Gelir ve Harcamalar (PCE)
  - Fed FOMC takvimi                   : Fed faiz kararı tarihleri
  - BLS veri servisi (API v1)          : ABD TÜFE ve tarım dışı istihdam son açıklanan değerleri
Çekilemeyen kaynak uydurulmaz; hata "sources" alanına yazılır, o kaynağın olayları listede yer almaz.
BLS açıklama tarihleri, PMI ve piyasa beklentileri ücretsiz/otomatik alınamadığı için yoktur.

Yalnızca Python standart kütüphanesi kullanır.
"""
import json
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import unescape

TR = timezone(timedelta(hours=3))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
AYLAR = {"Ocak": 1, "Şubat": 2, "Mart": 3, "Nisan": 4, "Mayıs": 5, "Haziran": 6, "Temmuz": 7,
         "Ağustos": 8, "Eylül": 9, "Ekim": 10, "Kasım": 11, "Aralık": 12}
EN_AY = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                     "August", "September", "October", "November", "December"], 1)}
EN_AY.update({m[:3]: i for m, i in list(EN_AY.items())})
AY_TR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

# TÜİK takviminden alınan bültenler: (aranan ad başlangıcı, tür, kısa başlık)
TUIK_KEYS = [
    ("Tüketici Fiyat Endeksi", "tufe", "TÜFE (enflasyon)"),
    ("Yurt İçi Üretici Fiyat Endeksi", "ufe", "Yurt içi ÜFE"),
    ("Dönemsel Gayrisafi Yurt İçi Hasıla", "gsyih", "GSYİH (büyüme)"),
    ("İşgücü İstatistikleri", "issizlik", "İşgücü / işsizlik"),
    ("Dış Ticaret İstatistikleri", "dis-ticaret", "Dış ticaret"),
    ("Ödemeler Dengesi", "odemeler", "Ödemeler dengesi (cari denge)"),
]


def http(url, data=None, headers=None, timeout=30, tries=3):
    h = {"User-Agent": UA, "Accept": "*/*"}
    h.update(headers or {})
    last = None
    for i in range(tries):  # geçici ağ hatalarında birkaç kez dene
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            if i < tries - 1:
                time.sleep(3 * (i + 1))
    raise last


def ev(d, kind, title, source, country, time=None, period=None, link=None, status="upcoming", utc=None):
    return {"date": d, "time": time, "utc": utc, "kind": kind, "title": title, "source": source,
            "country": country, "period": period, "link": link, "status": status}


def tuik(today):
    out = []
    for yil in sorted({today.year, (today + timedelta(days=40)).year}):
        raw = http(f"https://www.tuik.gov.tr/Kurumsal/GetYillikHaberBulteniListesi?yil={yil}",
                   headers={"X-Requested-With": "XMLHttpRequest", "Referer": "https://www.tuik.gov.tr/Kurumsal/Veri_Takvimi"})
        j = json.loads(raw)
        for lst, st in (("yayindaOlmayanlarList", "upcoming"), ("yayindaOlanlarList", "published")):
            for x in j.get(lst) or []:
                adi = x.get("adi") or ""
                hit = next((k for k in TUIK_KEYS if adi.startswith(k[0])), None)
                if not hit or not x.get("gTarih"):
                    continue
                dt = datetime.fromisoformat(x["gTarih"][:19])
                out.append(ev(dt.date().isoformat(), hit[1], hit[2], x.get("sorumluKisaAd") or "TÜİK", "TR",
                              time=dt.strftime("%H:%M"), period=x.get("donemi"), link=x.get("link"), status=st))
    if not out:
        raise RuntimeError("TÜİK takviminde beklenen bülten bulunamadı")
    return out


def tcmb():
    s = http("https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Takvim").decode("utf-8", "replace")
    i = s.find("PARA POLİTİKASI KURULU TOPLANTILARI")
    if i < 0:
        raise RuntimeError("TCMB takvim tablosu bulunamadı")
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", s[i:i + 60000], re.S):
        cells = [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        for col, kind, title in ((0, "ppk", "TCMB faiz kararı (PPK)"), (2, "enf-rapor", "TCMB Enflasyon Raporu")):
            if col < len(cells):
                m = re.fullmatch(r"(\d{1,2}) (\S+) (\d{4})", cells[col])
                if m and m.group(2) in AYLAR:
                    out.append(ev(date(int(m.group(3)), AYLAR[m.group(2)], int(m.group(1))).isoformat(), kind, title, "TCMB", "TR"))
    if not out:
        raise RuntimeError("TCMB tarihleri okunamadı")
    return out


def bea():
    raw = http("https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics").decode("utf-8", "replace")
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    raw = re.sub(r"\n[ \t]", "", raw)  # katlanmış satırları birleştir
    out = []
    for blk in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", raw, re.S):
        summ = (re.search(r"^SUMMARY:(.*)$", blk, re.M) or [None, ""])[1].replace("\\,", ",").strip()
        dts = re.search(r"^DTSTART[^:]*:(\d{8}T\d{6})(Z?)$", blk, re.M)
        if not dts:
            continue
        if summ.startswith("GDP (") or summ.startswith("GDP,"):
            kind, title = "abd-gsyih", "ABD GSYİH (" + ("öncü" if "Advance" in summ else "ikinci" if "Second" in summ else "üçüncü" if "Third" in summ else "tahmin") + " tahmin)"
        elif summ.startswith("Personal Income and Outlays"):
            kind, title = "abd-pce", "ABD kişisel gelir/harcama ve PCE enflasyonu"
        else:
            continue
        t = datetime.strptime(dts.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
        tr = t.astimezone(TR)
        q = re.search(r"(\d)(?:st|nd|rd|th) Quarter(?: and Year)? (\d{4})", summ)
        mo = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})", summ)
        period = f"{q.group(1)}. çeyrek {q.group(2)}" if q else f"{AY_TR[EN_AY[mo.group(1)]]} {mo.group(2)}" if mo else None
        out.append(ev(tr.date().isoformat(), kind, title, "BEA", "US", time=tr.strftime("%H:%M"), period=period, utc=t.isoformat()))
    if not out:
        raise RuntimeError("BEA takviminde GSYİH/PCE bulunamadı")
    return out


def fed(today):
    s = http("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").decode("utf-8", "replace")
    out = []
    for yil in (today.year, today.year + 1):
        i = s.find(f"{yil} FOMC Meetings")
        if i < 0:
            continue
        j = s.find("FOMC Meetings", i + 20)
        seg = s[i:j if j > 0 else i + 40000]
        for mon, days in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<', seg, re.S):
            mons = [EN_AY.get(m.strip()[:3]) for m in mon.split("/")]
            dd = re.findall(r"\d+", days)
            if not dd or not mons[-1]:
                continue
            m_last = mons[-1] if len(dd) > 1 and len(mons) > 1 else mons[0]
            y = yil + (1 if mons[0] == 12 and m_last == 1 else 0)
            d = date(y, m_last, int(dd[-1]))
            t_tr, utc = None, None
            try:  # FOMC kararı 14:00 New York saatinde açıklanır; yaz/kış saati zoneinfo ile hesaplanır
                from zoneinfo import ZoneInfo
                ny = datetime(d.year, d.month, d.day, 14, 0, tzinfo=ZoneInfo("America/New_York"))
                t_tr, utc = ny.astimezone(TR).strftime("%H:%M"), ny.astimezone(timezone.utc).isoformat()
            except Exception:  # noqa: BLE001  saat dilimi verisi yoksa ABD yaz saati kuralıyla hesapla
                t_tr, utc = _ny14(d)
            out.append(ev(d.isoformat(), "fomc", "Fed faiz kararı (FOMC)" + (" + ekonomik projeksiyonlar" if "*" in days else ""), "Fed", "US", time=t_tr, utc=utc))
    if not out:
        raise RuntimeError("Fed takvimi okunamadı")
    return out


def _ny14(d):
    """14:00 New York saatini ABD yaz saati kuralıyla (Mart'ın 2. pazarı – Kasım'ın 1. pazarı) UTC'ye çevirir."""
    def nth_sunday(y, m, n):
        first = date(y, m, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    dst = nth_sunday(d.year, 3, 2) <= d < nth_sunday(d.year, 11, 1)
    u = datetime(d.year, d.month, d.day, 14, 0, tzinfo=timezone.utc) + timedelta(hours=4 if dst else 5)
    return u.astimezone(TR).strftime("%H:%M"), u.isoformat()


def bls():
    body = json.dumps({"seriesid": ["CUUR0000SA0", "CES0000000001", "LNS14000000"]}).encode()
    j = json.loads(http("https://api.bls.gov/publicAPI/v1/timeseries/data/", data=body, headers={"Content-Type": "application/json"}))
    if j.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError("BLS: " + "; ".join(j.get("message") or [])[:150])
    def numeric(x):
        try:
            float(x["value"]); return True
        except (TypeError, ValueError):
            return False  # BLS, yayımlanmamış dönemlerde "-" verir: atla
    ser = {s["seriesID"]: [x for x in s["data"] if x["period"].startswith("M") and x["period"] != "M13" and numeric(x)] for s in j["Results"]["series"]}
    per = lambda x: f"{AY_TR[int(x['period'][1:])]} {x['year']}"
    latest = {}
    cpi = ser.get("CUUR0000SA0") or []
    # Yıllık değişim: hem o ay hem bir yıl önceki aynı ay bulunan EN SON dönem (eksik aylar atlanır, dönem açıkça yazılır)
    a = b = None
    for x in cpi:
        y = next((z for z in cpi if z["year"] == str(int(x["year"]) - 1) and z["period"] == x["period"]), None)
        if y:
            a, b = x, y
            break
    if a and b:
        if cpi[0] is not a:
            latest["US_CPI_NOTE"] = {"value": None, "period": per(cpi[0]), "name": "ABD TÜFE notu",
                                     "source": f"{per(cpi[0])} için bir yıl önceki ayın verisi BLS'de yok; yıllık değişim {per(a)} dönemine aittir"}
        if True:
            latest["US_CPI_YOY"] = {"value": round((float(a["value"]) / float(b["value"]) - 1) * 100, 1), "unit": "%", "period": per(a),
                                    "name": "ABD TÜFE (yıllık değişim)", "source": "BLS CPI-U endeksinden hesaplandı (mevsimsellikten arındırılmamış)"}
    nfp = ser.get("CES0000000001") or []
    if len(nfp) >= 2:
        latest["US_NFP_CHANGE"] = {"value": round(float(nfp[0]["value"]) - float(nfp[1]["value"])), "unit": "bin kişi", "period": per(nfp[0]),
                                   "name": "ABD tarım dışı istihdam (aylık değişim)", "source": "BLS CES serisinden hesaplandı"}
    un = ser.get("LNS14000000") or []
    if un:
        latest["US_UNEMP"] = {"value": float(un[0]["value"]), "unit": "%", "period": per(un[0]), "name": "ABD işsizlik oranı", "source": "BLS"}
    if not latest:
        raise RuntimeError("BLS verisi boş")
    return latest


def _rows(url):
    s = http(url).decode("utf-8", "replace")
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", s, re.S):
        c = [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        if any(c):
            out.append(c)
    return out


def _num(x):
    try:
        return float(x.replace(",", "."))
    except (AttributeError, ValueError):
        return None


TCMB_ENF = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Enflasyon+Verileri/"
TCMB_REPO = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/1+Hafta+Repo"


def tr_values():
    """Türkiye'nin son açıklanan TÜFE, Yİ-ÜFE ve politika faizi değerleri (TCMB'nin resmî tabloları; TÜFE/ÜFE TÜİK verisidir)."""
    latest = {}
    for path, key, name in (("Tuketici+Fiyatlari", "TR_CPI", "Türkiye TÜFE"), ("Uretici+Fiyatlari", "TR_PPI", "Türkiye Yİ-ÜFE")):
        row = next((r for r in _rows(TCMB_ENF + path) if re.fullmatch(r"\d{2}-\d{4}", r[0] or "")), None)
        vals = [v for v in (_num(x) for x in (row or [])[1:]) if v is not None]
        if not row or len(vals) < 2:
            raise RuntimeError(f"{name} tablosu okunamadı")
        m, y = row[0].split("-")
        per = f"{AY_TR[int(m)]} {y}"
        src = "TÜİK verisi, TCMB enflasyon tablosu"
        latest[key + "_YOY"] = {"value": vals[0], "unit": "%", "period": per, "name": name + " (yıllık)", "source": src}
        latest[key + "_MOM"] = {"value": vals[1], "unit": "%", "period": per, "name": name + " (aylık)", "source": src}
    rates = [(r[0], _num(r[-1])) for r in _rows(TCMB_REPO) if re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", r[0] or "") and _num(r[-1]) is not None]
    if not rates:
        raise RuntimeError("TCMB politika faizi tablosu okunamadı")
    d, v = rates[-1]
    iso_d = datetime.strptime(d, "%d.%m.%Y").date().isoformat()
    latest["TR_POLICY_RATE"] = {"value": v, "unit": "%", "date": iso_d, "prev": rates[-2][1] if len(rates) > 1 else None,
                                "period": f"{d} tarihinden itibaren", "name": "TCMB politika faizi (1 hafta repo)", "source": "TCMB faiz oranları tablosu"}
    return latest


TCMB_PPK = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/PPK/"
_AY_NO = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12}


def _text(raw):
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", raw)))


def tcmb_decision(today=None):
    """Son PPK faiz kararı (TCMB 'Faiz Oranlarına İlişkin Basın Duyurusu').
    Faiz tablosu yalnızca DEĞİŞİKLİKLERİ yazar; 'sabit tutma' kararları yalnızca bu duyurularda görünür."""
    today = today or datetime.now(TR).date()
    for year in (today.year, today.year - 1):
        page = http(f"{TCMB_PPK}{year}").decode("utf-8", "replace")
        nums = sorted({int(n) for n in re.findall(rf"/basin/{year}/duy{year}-(\d+)", page, re.I)}, reverse=True)
        for n in nums[:6]:   # en yeni duyurulardan başla; "Toplantı Özeti" olanları atla
            url = f"https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+menu/duyurular/basin/{year}/duy{year}-{n:02d}"
            t = _text(http(url).decode("utf-8", "replace"))
            m = re.search(r"Sayı: \d{4}-\d+ (\d{1,2}) (\w+) (\d{4}) Faiz Oranlarına İlişkin Basın Duyurusu", t)
            k = re.search(r"politika faizi olan bir hafta vadeli repo ihale faiz oranının (.{0,120}?) karar vermiştir", t)
            if not (m and k):
                continue
            ay = _AY_NO.get(m.group(2).lower().replace("i̇", "i"))
            if not ay:
                raise RuntimeError("TCMB karar tarihi okunamadı")
            d = date(int(m.group(3)), ay, int(m.group(1))).isoformat()
            vals = [float(x.replace(",", ".")) for x in re.findall(r"yüzde (\d+(?:,\d+)?)", k.group(1))]
            if "sabit" in k.group(1) and vals:
                act, val, prev = "sabit bıraktı", vals[0], vals[0]
            elif len(vals) >= 2 and re.search(r"indiril|düşürül", k.group(1)):
                act, val, prev = "indirdi", vals[1], vals[0]
            elif len(vals) >= 2 and re.search(r"yükseltil|artırıl", k.group(1)):
                act, val, prev = "artırdı", vals[1], vals[0]
            else:
                raise RuntimeError("TCMB karar cümlesi okunamadı")
            return {"TR_POLICY_RATE": {"value": val, "unit": "%", "date": d, "prev": prev, "action": act,
                                       "period": f"{d[8:10]}.{d[5:7]}.{d[:4]} kararı", "name": "TCMB politika faizi (1 hafta repo)",
                                       "source": f"TCMB faiz kararı basın duyurusu ({year}-{n:02d})"}}
    raise RuntimeError("TCMB faiz kararı duyurusu bulunamadı")


def _frac(s):
    """'3-3/4' → 3.75, '4' → 4.0"""
    m = re.fullmatch(r"(\d+)(?:-(\d+)/(\d+))?", s.strip())
    return None if not m else int(m.group(1)) + (int(m.group(2)) / int(m.group(3)) if m.group(2) else 0)


def fed_decision():
    """Son FOMC açıklamasındaki federal fon faizi hedef aralığı ve kararın yönü (federalreserve.gov)."""
    rss = http("https://www.federalreserve.gov/feeds/press_monetary.xml").decode("utf-8", "replace")
    it = next(((l, d) for t, l, d in re.findall(r"<item>.*?<title>(.*?)</title>.*?<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>.*?<pubDate>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</pubDate>", rss, re.S)
               if "FOMC statement" in t), None)
    if not it:
        raise RuntimeError("Fed: FOMC açıklaması bulunamadı")
    s = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", http(it[0].strip()).decode("utf-8", "replace"))))
    m = re.search(r"decided to (\w+) the target range for the federal funds rate (?:by [^.]*? )?(?:at|to) ([\d\-/]+) to ([\d\-/]+) percent", s)
    if not m:
        raise RuntimeError("Fed: hedef aralık cümlesi okunamadı")
    lo, hi = _frac(m.group(2)), _frac(m.group(3))
    act = {"maintain": "sabit bıraktı", "lower": "indirdi", "raise": "artırdı"}.get(m.group(1).lower(), m.group(1))
    pm = re.search(r"(\d{1,2}) (\w{3}) (\d{4})", it[1])   # "Wed, 9 Dec 2026 …" — gün tek haneli olabilir
    if not pm:
        raise RuntimeError("Fed: açıklama tarihi okunamadı")
    d = datetime.strptime(" ".join(pm.groups()), "%d %b %Y").date().isoformat()
    return {"US_FED_RANGE": {"value": hi, "low": lo, "high": hi, "unit": "%", "date": d, "action": act,
                             "period": f"{d[8:10]}.{d[5:7]}.{d[:4]} kararı", "name": "Fed politika faizi (hedef aralık)", "source": "Fed FOMC açıklaması"}}


def collect(today=None):
    today = today or datetime.now(TR).date()
    lo, hi = (today - timedelta(days=10)).isoformat(), (today + timedelta(days=75)).isoformat()
    events, sources, latest = [], {}, {}
    for name, fn in (("TÜİK", lambda: tuik(today)), ("TCMB", tcmb), ("BEA", bea), ("Fed", lambda: fed(today))):
        try:
            got = fn()
            events += [e for e in got if lo <= e["date"] <= hi]
            sources[name] = "ok"
        except Exception as e:  # noqa: BLE001
            sources[name] = f"hata: {type(e).__name__}: {str(e)[:120]}"
    # Açıklanan son değerler: her kaynak ayrı; başarısız olanın değeri bir önceki çekimden korunur (fetch_prices.py)
    # TCMB-karar, TCMB-veri'den SONRA çalışır: tablodaki politika faizini (yalnızca değişiklikler) en son kararla günceller.
    for name, fn in (("BLS", bls), ("TCMB-veri", tr_values), ("TCMB-karar", lambda: tcmb_decision(today)), ("Fed-karar", fed_decision)):
        try:
            got = fn()
            old = latest.get("TR_POLICY_RATE", {}).get("date", "")
            if name == "TCMB-karar" and old > got["TR_POLICY_RATE"]["date"]:
                got = {}   # tablo duyurudan daha yeniyse tablo kalır
            latest.update(got)
            sources[name] = "ok"
        except Exception as e:  # noqa: BLE001
            sources[name] = f"hata: {type(e).__name__}: {str(e)[:120]}"
    # Aynı olay iki kez gelmesin (ör. TÜİK takviminde TCMB bülteni)
    for e in events:  # TÜİK dışındaki kaynaklar yayım durumu vermez: tarihi geçmişse "açıklandı" say
        if e["status"] == "upcoming" and e["date"] < today.isoformat():
            e["status"] = "published"
    seen, uniq = set(), []
    for e in sorted(events, key=lambda e: (e["date"], e["time"] or "99", e["kind"])):
        k = (e["date"], e["kind"], e["period"])
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    return {"generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "events": uniq, "latest": latest, "sources": sources,
            "missing": ["BLS açıklama tarihleri (ABD TÜFE, istihdam)", "PMI", "piyasa beklentileri"]}


def ics(cal, today=None):
    """iPhone/Google Takvim'e abone olunabilir takvim. Saatli olaylarda 30 dk önce, tüm gün olaylarda 09:00'da uyarı."""
    today = today or datetime.now(TR).date()
    esc = lambda s: str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Finans23//Ekonomik Takvim//TR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         "X-WR-CALNAME:Finans23 Ekonomik Takvim", "X-WR-TIMEZONE:Europe/Istanbul",
         "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"]
    for e in cal["events"]:
        if e["status"] != "upcoming" or e["date"] < today.isoformat():
            continue
        uid = re.sub(r"[^a-z0-9-]", "", f"{e['kind']}-{e['date']}-{e['country']}".lower()) + "@finans23"
        desc = f"Kaynak: {e['source']} (resmî takvim). " + (f"Dönem: {e['period']}. " if e.get("period") else "") + \
               ("Saat bilgisi kaynakta yok. " if not e.get("time") else "") + "Beklenti verisi: Veri yok. Finans23'te Rapor sekmesine bak."
        L += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}", f"SUMMARY:{esc(('🇹🇷 ' if e['country'] == 'TR' else '🇺🇸 ') + e['title'])}", f"DESCRIPTION:{esc(desc)}"]
        if e.get("link"):
            L.append(f"URL:{e['link']}")
        if e.get("time"):
            hh, mm = e["time"].split(":")
            start = datetime(*map(int, e["date"].split("-")), int(hh), int(mm), tzinfo=TR).astimezone(timezone.utc)
            L += [f"DTSTART:{start.strftime('%Y%m%dT%H%M%SZ')}", f"DTEND:{(start + timedelta(minutes=15)).strftime('%Y%m%dT%H%M%SZ')}",
                  "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT30M", f"DESCRIPTION:{esc(e['title'])}", "END:VALARM"]
        else:
            d = e["date"].replace("-", "")
            nd = (date(*map(int, e["date"].split("-"))) + timedelta(days=1)).strftime("%Y%m%d")
            L += [f"DTSTART;VALUE=DATE:{d}", f"DTEND;VALUE=DATE:{nd}",
                  "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:PT9H", f"DESCRIPTION:{esc(e['title'])}", "END:VALARM"]
        L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return "\r\n".join(L) + "\r\n"


if __name__ == "__main__":
    c = collect()
    print(json.dumps(c["sources"], ensure_ascii=False))
    for e in c["events"]:
        if e["status"] == "upcoming":
            print(e["date"], e["time"] or "--:--", e["country"], e["source"], "|", e["title"], "|", e["period"] or "")
    print(json.dumps(c["latest"], ensure_ascii=False, indent=1))
