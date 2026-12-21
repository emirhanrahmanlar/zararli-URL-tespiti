"""Veri hatalarının etkisini gösteren deney.

Aynı model ve aynı özelliklerle üç senaryo karşılaştırılır:
  A) Ham veri: ters etiketler duruyor, http/https/www özellik olarak veriliyor, rastgele bölme
  B) Ham etiketler, ama http/www çıkarılmış ve alan adına göre bölünmüş
  C) B + düzeltilmiş PhishStorm etiketleri (projede kullanılan yöntem)
Ayrıca A modelinin, yalnızca başına http:// eklenince kararını ne kadar değiştirdiği ölçülür.

Çalıştırma:  python -m src.deney
"""
import json

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

from src.ozellikler import OZELLIKLER, ozellik_tablosu, parcala
from src.veri import KOK, TOHUM, bol, etiket_duzelt, ham_oku, temizle_tablo

N = 150_000


def rf():
    return RandomForestClassifier(n_estimators=100, min_samples_leaf=3, random_state=TOHUM, n_jobs=-1)


def skor(y, t):
    return {"accuracy": accuracy_score(y, t), "f1_macro": f1_score(y, t, average="macro")}


def main():
    ham = ham_oku()
    duzgun = etiket_duzelt(ham)
    ham = ham.assign(dogru=duzgun["type"])
    df, _ = temizle_tablo(ham)
    df = df.sample(N, random_state=TOHUM).reset_index(drop=True)
    X = ozellik_tablosu(df["temiz"])
    k = df["url"].str.lower().str.strip()
    onek = pd.DataFrame({"http": k.str.startswith("http://"), "https": k.str.startswith("https://"),
                         "www": k.str.contains(r"^(?:https?://)?www\.")}).astype("float32")
    sonuc = {}

    # A) sızıntılı kurulum
    XA = pd.concat([X, onek], axis=1)
    e, t = train_test_split(np.arange(N), test_size=.2, stratify=df["type"], random_state=TOHUM)
    m = rf().fit(XA.iloc[e], df["type"].iloc[e])
    sonuc["A"] = skor(df["type"].iloc[t], m.predict(XA.iloc[t]))
    # güvenli linklerin yalnızca önekini değiştir
    g = t[(df["type"].iloc[t] == "benign").to_numpy() & (onek["http"].iloc[t] == 0).to_numpy()
          & (onek["https"].iloc[t] == 0).to_numpy()]
    G = XA.iloc[g].copy()
    sonuc["A_guvenli_yanlis_alarm_oneksiz"] = float((m.predict(G) != "benign").mean())
    G["http"], G["www"] = 1.0, 1.0
    sonuc["A_guvenli_yanlis_alarm_http_www"] = float((m.predict(G) != "benign").mean())

    # B ve C) aynı bölme, farklı etiket
    tablo = X.assign(grup=[parcala(u)["kayitli"] for u in df["temiz"]], tip=df["dogru"])
    e, t = bol(tablo)
    for ad, y in (("B", df["type"]), ("C", df["dogru"])):
        m = rf().fit(X.iloc[e], y.iloc[e])
        sonuc[ad] = skor(y.iloc[t], m.predict(X.iloc[t]))
    (KOK / "sonuclar/deney.json").write_text(json.dumps(sonuc, indent=2))
    print(json.dumps(sonuc, indent=2))


if __name__ == "__main__":
    main()
