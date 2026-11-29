"""
Finans23 — zamanlanmış yedek arşivi (ÖZEL / private bir depoda çalıştırılmak üzere).

Ne yapar:
  Finans23'ün eşitleme Gist'indeki son yedeği okur ve bu depodaki archive/ klasörüne
  zaman damgalı bir dosya olarak yazar. Önce uygulamanın günlük yedek dosyasını
  (finans23-gunluk-yedek.json), yoksa eşitleme dosyasını (finans23-data.json) alır.

Güvenlik:
  - Token ve Gist ID koda yazılmaz; GitHub Actions Secrets'tan (GIST_TOKEN, GIST_ID) okunur.
  - Yedek içeriği log'a YAZILMAZ; yalnızca dosya adı, boyut ve şifreli olup olmadığı yazılır.
  - Uygulamada şifreleme açıksa arşiv de şifreli kalır (bu script şifre çözmez).
  - Şifreleme kapalıysa arşiv dosyaları düz JSON'dur: depoyu ÖZEL tut.

Saklama:
  MAX_BACKUPS (varsayılan 90) kadar dosya tutulur; daha eskileri çalışma ağacından silinir.
  Silinen dosyalar git geçmişinde kalır (git log / GitHub geçmişinden geri alınabilir).
  MAX_BACKUPS=0 → hiçbir dosya silinmez.

Yalnızca Python standart kütüphanesi kullanır.
"""
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

TR = timezone(timedelta(hours=3))
ARCHIVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive")
FILES = ["finans23-gunluk-yedek.json", "finans23-data.json"]


def fail(msg):
    print("HATA: " + msg)
    sys.exit(1)


def get(url, token):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "finans23-archive",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    token = os.environ.get("GIST_TOKEN", "").strip()
    gist = os.environ.get("GIST_ID", "").strip()
    try:
        keep = int(os.environ.get("MAX_BACKUPS", "90") or "90")
    except ValueError:
        keep = 90
    if not token or not gist:
        fail("GIST_TOKEN ve/veya GIST_ID secret'ı tanımlı değil (Settings > Secrets and variables > Actions).")

    try:
        g = json.loads(get(f"https://api.github.com/gists/{gist}", token))
    except urllib.error.HTTPError as e:  # type: ignore[attr-defined]
        fail(f"Gist okunamadı (HTTP {e.code}). Token süresi/izni veya Gist ID'yi kontrol et.")
    except Exception as e:  # noqa: BLE001
        fail(f"Gist okunamadı ({type(e).__name__}).")

    files = g.get("files") or {}
    name = next((n for n in FILES if n in files), None)
    if not name:
        fail("Gist'te Finans23 dosyası bulunamadı.")
    f = files[name]
    raw = f.get("content") or ""
    if f.get("truncated") and f.get("raw_url"):
        raw = get(f["raw_url"], token).decode("utf-8")

    try:
        obj = json.loads(raw)
    except ValueError:
        fail(f"{name} geçerli JSON değil; arşivlenmedi.")
    ok_shape = (isinstance(obj, dict) and (obj.get("format") in ("finans23-sync", "finans23-daily-backup") or isinstance(obj.get("assets"), list)))
    if not ok_shape:
        fail(f"{name} Finans23 biçiminde değil; arşivlenmedi.")

    os.makedirs(ARCHIVE, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()

    existing = sorted(x for x in os.listdir(ARCHIVE) if x.startswith("finans23-") and x.endswith(".json"))
    if existing:
        with open(os.path.join(ARCHIVE, existing[-1]), "rb") as fh:
            if hashlib.sha256(fh.read()).hexdigest() == digest:
                print("Son arşivle aynı içerik; yeni dosya yazılmadı.")
                return

    kind = "gunluk" if name.startswith("finans23-gunluk") else "esitleme"
    out = f"finans23-{datetime.now(TR).strftime('%Y-%m-%d_%H%M')}-{kind}.json"
    with open(os.path.join(ARCHIVE, out), "wb") as fh:
        fh.write(data)
    print(f"Arşivlendi: archive/{out} · {len(data)} bayt · şifreli: {'evet' if obj.get('enc') else 'HAYIR'}")

    if keep > 0:
        files_now = sorted(x for x in os.listdir(ARCHIVE) if x.startswith("finans23-") and x.endswith(".json"))
        old = files_now[:-keep] if len(files_now) > keep else []
        for x in old:
            os.remove(os.path.join(ARCHIVE, x))
        if old:
            print(f"Saklama sınırı ({keep}): {len(old)} eski dosya çalışma ağacından kaldırıldı (git geçmişinde duruyor).")


if __name__ == "__main__":
    main()
