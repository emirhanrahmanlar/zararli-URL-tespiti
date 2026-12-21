"""Kayıtlı modeli yükler; tek bir link için tahmin ve gerekçe üretir."""
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from src.ozellikler import OZELLIK_ADLARI, ozellik_cikar, parcala, temizle
from src.veri import KOK

# 0/1 değerli özellikler arayüzde "var / yok" diye yazılır
VAR_YOK = {"et_isareti", "ip_adresi", "port_var", "marka_taklidi", "link_kisaltici",
           "riskli_tld", "yaygin_tld", "zararli_uzanti", "php_var", "html_var",
           "yolda_alan_adi"}

# Uygulama kuralı (modelin parçası DEĞİL, skorlara dahil edilmez): model bu resmi
# adreslere phishing derse uyarı yumuşatılır. Tam eşleşme aranır; böylece
# garantibbva.com.tr.sahte.xyz gibi taklitler kuraldan yararlanamaz.
BILINEN_SITELER = {
    "google.com", "accounts.google.com", "microsoft.com", "login.microsoftonline.com",
    "apple.com", "icloud.com", "amazon.com", "amazon.com.tr", "paypal.com", "github.com",
    "facebook.com", "instagram.com", "linkedin.com", "x.com", "netflix.com",
    "garantibbva.com.tr", "ziraatbank.com.tr", "isbank.com.tr", "akbank.com",
    "yapikredi.com.tr", "vakifbank.com.tr", "halkbank.com.tr", "qnb.com.tr",
    "trendyol.com", "hepsiburada.com", "n11.com", "sahibinden.com", "ptt.gov.tr",
}
# Bu uzantılar yalnızca doğrulanmış kurumlara verilir
KURUM_UZANTILARI = {"gov.tr", "edu.tr", "bel.tr", "pol.tr", "tsk.tr", "k12.tr"}


@lru_cache(maxsize=1)
def paket() -> dict:
    return joblib.load(KOK / "models" / "model.joblib")


def _bicim(ozellik: str, deger: float) -> str:
    if ozellik in VAR_YOK:
        return "var" if deger else "yok"
    if "orani" in ozellik:
        return f"%{deger * 100:.0f}"
    if "entropi" in ozellik:
        return f"{deger:.2f}".replace(".", ",")
    return f"{deger:.0f}"


def incele(url: str) -> dict:
    """URL -> sınıf, olasılıklar, parçalar ve karara en çok etki eden özellikler."""
    pk = paket()
    model, ozellikler = pk["model"], pk["ozellikler"]
    temiz = temizle(url)
    p = parcala(temiz)
    x = np.array(ozellik_cikar(temiz, p), dtype=np.float32)

    # İlk satır: linkin kendisi. Sonraki satırlar: her seferinde TEK özelliği
    # güvenli linklerin tipik (medyan) değeriyle değiştirilmiş kopyalar.
    tipik = np.array([pk["tipik"][o] for o in ozellikler], dtype=np.float32)
    deneme = np.vstack([x, np.tile(x, (len(x), 1))])
    deneme[np.arange(1, len(x) + 1), np.arange(len(x))] = tipik
    olas = model.predict_proba(pd.DataFrame(deneme, columns=ozellikler))

    b = pk["siniflar"].index("benign")
    risk = 1 - olas[:, b]
    etki = risk[0] - risk[1:]        # + : bu özellik riski artırıyor, - : azaltıyor
    sira = np.argsort(-np.abs(etki))
    nedenler = [
        {"ad": OZELLIK_ADLARI[ozellikler[i]], "deger": _bicim(ozellikler[i], float(x[i])),
         "tipik": _bicim(ozellikler[i], float(tipik[i])), "etki": round(float(etki[i]) * 100, 1)}
        for i in sira if abs(etki[i]) >= 0.005
    ][:6]
    sinif = pk["siniflar"][int(olas[0].argmax())]
    bilinen = p["host"] in BILINEN_SITELER or p["uzanti"] in KURUM_UZANTILARI
    if sinif == "phishing" and bilinen:
        durum = "bilinen"                # model phishing dedi ama adres resmi listede
    elif sinif == "benign" and risk[0] >= 0.5:
        durum = "kararsiz"               # en olası sınıf güvenli, ama zararlıların toplamı daha büyük
    else:
        durum = sinif
    return {
        "sinif": sinif,
        "durum": durum,
        "olasiliklar": {s: round(float(v), 4) for s, v in zip(pk["siniflar"], olas[0])},
        "risk": round(float(risk[0]), 4),
        "parcalar": {
            "alt": p["alt"], "kayitli": p["kayitli"], "port": p["port"],
            "yol": p["yol"], "sorgu": p["sorgu"], "ip": p["ip"],
        },
        "nedenler": nedenler,
    }
