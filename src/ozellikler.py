"""URL'yi temizleyen ve sayısal özelliklere çeviren fonksiyonlar.

Eğitim ve web uygulaması AYNI fonksiyonları kullanır. Böylece modelin eğitimde
gördüğü özellikler ile canlıda gördüğü özellikler birebir aynı hesaplanır.
"""
import html
import ipaddress
import math
import re
from collections import Counter

import numpy as np
import pandas as pd
import tldextract

# suffix_list_urls=() : internete çıkmadan, paketle gelen alan adı uzantı listesini kullan
_tld = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)

SUPHELI_KELIMELER = [
    "login", "signin", "logon", "verify", "account", "update", "secure", "security",
    "confirm", "password", "banking", "webscr", "wallet", "invoice", "billing",
    "suspend", "unlock", "recover", "authenticate", "validation", "credential",
]
MARKALAR = [
    "paypal", "apple", "icloud", "google", "gmail", "facebook", "instagram", "whatsapp",
    "microsoft", "office365", "outlook", "onedrive", "amazon", "netflix", "ebay",
    "battle", "runescape", "steam", "dropbox", "adobe", "linkedin", "wellsfargo",
    "chase", "bankofamerica", "hsbc", "santander", "bradesco", "itau", "dhl", "fedex",
]
KISALTICILAR = {
    "bit.ly", "goo.gl", "t.co", "tinyurl.com", "ow.ly", "is.gd", "buff.ly", "adf.ly",
    "cutt.ly", "rebrand.ly", "shorturl.at", "tiny.cc", "rb.gy", "iplogger.org",
}
RISKLI_TLD = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "club", "online", "site", "icu", "live",
    "stream", "review", "win", "bid", "loan", "work", "click", "link", "cloud", "pw",
    "info", "ws", "cc",
}
YAYGIN_TLD = {"com", "org", "net", "edu", "gov"}
ZARARLI_UZANTI = re.compile(
    r"\.(exe|scr|bat|cmd|msi|apk|jar|vbs|ps1|dll|bin|sh|zip|rar|7z|iso|doc|docm|xls|xlsm|"
    r"m|mips|mipsel|mpsl|arm|arm5|arm6|arm7|x86|ppc|sh4|spc|m68k|i586|i686)$"
)

# Özelliklerin arayüzde ve raporda görünen adları (sıra, modelin girdi sırasıdır)
OZELLIK_ADLARI = {
    "url_uzunluk": "URL uzunluğu",
    "alan_uzunluk": "Alan adı uzunluğu",
    "yol_uzunluk": "Yol (path) uzunluğu",
    "sorgu_uzunluk": "Sorgu (query) uzunluğu",
    "alan_nokta": "Alan adındaki nokta sayısı",
    "alt_alan_sayisi": "Alt alan adı sayısı",
    "alan_tire": "Alan adındaki tire sayısı",
    "yol_tire": "Yoldaki tire sayısı",
    "alt_cizgi": "Alt çizgi sayısı",
    "yol_derinligi": "Klasör derinliği",
    "parametre_sayisi": "Parametre sayısı",
    "yuzde_sayisi": "% ile kodlanmış karakter sayısı",
    "et_isareti": "@ işareti var mı",
    "rakam_sayisi": "Rakam sayısı",
    "rakam_orani": "Rakam oranı",
    "alan_rakam_orani": "Alan adındaki rakam oranı",
    "ozel_karakter_orani": "Özel karakter oranı",
    "alan_entropi": "Alan adının rastgeleliği (entropi)",
    "url_entropi": "URL'nin rastgeleliği (entropi)",
    "en_uzun_kelime": "En uzun kelimenin uzunluğu",
    "alan_sesli_orani": "Alan adındaki sesli harf oranı",
    "ip_adresi": "Alan adı yerine IP adresi",
    "port_var": "Standart dışı port",
    "supheli_kelime": "Şüpheli kelime sayısı",
    "marka_taklidi": "Marka taklidi",
    "link_kisaltici": "Link kısaltma servisi",
    "riskli_tld": "Riskli alan adı uzantısı",
    "yaygin_tld": "Yaygın uzantı (com/org/net/edu/gov)",
    "zararli_uzanti": "Çalıştırılabilir/arşiv dosya uzantısı",
    "php_var": "PHP sayfası",
    "html_var": "HTML sayfası",
    "yolda_alan_adi": "Yolun içinde başka alan adı",
}
OZELLIKLER = list(OZELLIK_ADLARI)


def temizle(url: str) -> str:
    """URL'yi ortak bir biçime getirir.

    http(s):// ve www. ATILIR: veri setinde bunlar bağlantının zararlı olup
    olmadığını değil, hangi kaynaktan toplandığını gösteriyor (veri sızıntısı).
    """
    u = str(url).strip().strip("'\"").strip()
    for _ in range(5):                      # &amp;amp; gibi iç içe kaçışları çöz
        yeni = html.unescape(u)
        if yeni == u:
            break
        u = yeni
    u = re.sub(r"\s+", "", u.lower())
    u = re.sub(r"^(?:[a-z][a-z0-9+.\-]*:)?//", "", u)
    u = re.sub(r"^www\.", "", u)
    u = re.sub(r"^([^/?#]+):(?:80|443)(?=[/?#]|$)", r"\1", u)
    return u.rstrip("/")


def parcala(temiz: str) -> dict:
    """Temiz URL'yi alan adı, yol ve sorgu parçalarına ayırır."""
    m = re.match(r"^([^/?#]*)([^?#]*)(?:\?([^#]*))?", temiz)
    yetki, yol, sorgu = m.group(1), m.group(2) or "", m.group(3) or ""
    host = yetki.rsplit("@", 1)[-1]
    port = ""
    p = re.match(r"^(.*):(\d+)$", host)
    if p:
        host, port = p.groups()
    try:
        ipaddress.ip_address(host.strip("[]"))
        ip = True
    except ValueError:
        ip = False
    if ip:
        alt, ad, uzanti, kayitli = "", host, "", host
    else:
        e = _tld(host)
        alt, ad, uzanti = e.subdomain, e.domain, e.suffix
        kayitli = f"{ad}.{uzanti}" if uzanti else (ad or host)
    return dict(host=host, port=port, yol=yol, sorgu=sorgu, ip=ip, alt=alt, ad=ad,
                uzanti=uzanti, kayitli=kayitli, yetki=yetki)


def entropi(s: str) -> float:
    """Shannon entropisi: karakterler ne kadar dağınıksa değer o kadar büyük."""
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


def _marka_taklidi(p: dict) -> int:
    """Marka adı geçiyor ama site o markaya ait görünmüyorsa 1."""
    if p["ip"] or p["ad"] in MARKALAR:
        return 0
    for m in MARKALAR:
        if re.search(rf"(^|[.\-]){m}([.\-]|$)", p["alt"]):
            return 1
        if len(m) >= 5 and m in p["ad"]:
            return 1
        if re.search(rf"(^|[/.=]){m}\.(com|net)", p["yol"] + p["sorgu"]):
            return 1
    return 0


def ozellik_cikar(temiz: str, p: dict | None = None) -> list:
    """Temizlenmiş tek bir URL için OZELLIKLER sırasında sayı listesi döndürür."""
    p = p or parcala(temiz)
    host, yol, sorgu = p["host"], p["yol"], p["sorgu"]
    n, nh = max(len(temiz), 1), max(len(host), 1)
    rakam = sum(c.isdigit() for c in temiz)
    harfler = [c for c in host if c.isalpha()]
    son_uzanti = p["uzanti"].rsplit(".", 1)[-1]
    kelimeler = re.split(r"[^a-z0-9]+", temiz)
    deger = {
        "url_uzunluk": len(temiz),
        "alan_uzunluk": len(host),
        "yol_uzunluk": len(yol),
        "sorgu_uzunluk": len(sorgu),
        "alan_nokta": host.count("."),
        "alt_alan_sayisi": len([x for x in p["alt"].split(".") if x]),
        "alan_tire": host.count("-"),
        "yol_tire": yol.count("-"),
        "alt_cizgi": temiz.count("_"),
        "yol_derinligi": yol.count("/"),
        "parametre_sayisi": sorgu.count("="),
        "yuzde_sayisi": temiz.count("%"),
        "et_isareti": int("@" in temiz),
        "rakam_sayisi": rakam,
        "rakam_orani": rakam / n,
        "alan_rakam_orani": sum(c.isdigit() for c in host) / nh,
        "ozel_karakter_orani": sum(not c.isalnum() for c in temiz) / n,
        "alan_entropi": entropi(host),
        "url_entropi": entropi(temiz),
        "en_uzun_kelime": max(map(len, kelimeler)),
        "alan_sesli_orani": sum(c in "aeiou" for c in harfler) / max(len(harfler), 1),
        "ip_adresi": int(p["ip"]),
        "port_var": int(bool(p["port"])),
        "supheli_kelime": sum(k in temiz for k in SUPHELI_KELIMELER),
        "marka_taklidi": _marka_taklidi(p),
        "link_kisaltici": int(p["kayitli"] in KISALTICILAR),
        "riskli_tld": int(son_uzanti in RISKLI_TLD),
        "yaygin_tld": int(p["uzanti"] in YAYGIN_TLD),
        "zararli_uzanti": int(bool(ZARARLI_UZANTI.search(yol))),
        "php_var": int(".php" in yol),
        "html_var": int(bool(re.search(r"\.s?html?($|/)", yol))),
        "yolda_alan_adi": int(bool(re.search(r"[a-z0-9\-]+\.(com|net|org)(\W|$)", yol + sorgu))),
    }
    return [float(deger[o]) for o in OZELLIKLER]


def ozellik_tablosu(temiz_urller) -> pd.DataFrame:
    """Birden çok temiz URL için özellik tablosu (satır = URL, sütun = özellik)."""
    return pd.DataFrame(
        np.array([ozellik_cikar(u) for u in temiz_urller], dtype=np.float32),
        columns=OZELLIKLER,
    )
