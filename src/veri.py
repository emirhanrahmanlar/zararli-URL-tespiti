"""Kaggle veri setini okur, etiket hatasını düzeltir, temizler, eğitim/test olarak böler."""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from src.ozellikler import ozellik_cikar, parcala, temizle, OZELLIKLER

KOK = Path(__file__).resolve().parent.parent
HAM_VERI = KOK / "data" / "malicious_phish.csv"
ISLENMIS = KOK / "data" / "islenmis.pkl"
TOHUM = 42

# Dosyanın sonunda PhishStorm veri setinden gelen iki ardışık blok var: önce phishing,
# sonra 48.009 meşru link. Kaggle dosyasında bu iki bloğun etiketi TERS yazılmış.
# (PhishStorm'un kendi sayfası: 48.009 meşru + 48.009 phishing)
PHISHSTORM_BAS = 555_186       # phishing bloğunun ilk satırı
PHISHSTORM_ORTA = 603_182      # meşru bloğun ilk satırı (651.191 - 48.009)


def ham_oku() -> pd.DataFrame:
    if not HAM_VERI.exists():
        raise FileNotFoundError(
            "data/malicious_phish.csv bulunamadı. Kaggle'dan indirip data/ klasörüne koyun: "
            "https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset"
        )
    return pd.read_csv(HAM_VERI)


def etiket_duzelt(df: pd.DataFrame) -> pd.DataFrame:
    """PhishStorm bloğundaki ters etiketleri düzeltir."""
    assert len(df) == 651_191, "Dosya beklenen sürüm değil; satır konumları geçersiz olur."
    df = df.copy()
    tip = df["type"].to_numpy(dtype=object).copy()
    sira = np.arange(len(df))
    ilk = (sira >= PHISHSTORM_BAS) & (sira < PHISHSTORM_ORTA) & (tip == "benign")
    son = (sira >= PHISHSTORM_ORTA) & (tip == "phishing")
    tip[ilk], tip[son] = "phishing", "benign"
    df["type"] = tip
    df.attrs["duzeltilen"] = int(ilk.sum() + son.sum())
    return df


def temizle_tablo(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """URL'leri normalize eder; boş, çelişkili ve tekrar eden satırları atar."""
    adim = {"ham": len(df)}
    df = df.assign(temiz=[temizle(u) for u in df["url"]])
    df = df[df["temiz"].str.len() > 3]
    adim["bos_sonrasi"] = len(df)
    celiskili = df.groupby("temiz")["type"].transform("nunique") > 1
    df = df[~celiskili]
    adim["celiski_sonrasi"] = len(df)
    df = df.drop_duplicates("temiz").reset_index(drop=True)
    adim["tekrar_sonrasi"] = len(df)
    return df, adim


def hazirla() -> tuple[pd.DataFrame, dict]:
    """Ham dosyadan modele hazır tabloya kadar bütün adımlar."""
    df = etiket_duzelt(ham_oku())
    duzeltilen = df.attrs["duzeltilen"]
    df, adim = temizle_tablo(df)
    adim["duzeltilen_etiket"] = duzeltilen
    parcalar = [parcala(u) for u in df["temiz"]]
    X = np.array([ozellik_cikar(u, p) for u, p in zip(df["temiz"], parcalar)], dtype=np.float32)
    tablo = pd.DataFrame(X, columns=OZELLIKLER)
    tablo["grup"] = [p["kayitli"] for p in parcalar]
    tablo["tip"] = df["type"].to_numpy()
    tablo["temiz"] = df["temiz"].to_numpy()
    return tablo, adim


def bol(tablo: pd.DataFrame):
    """%80 eğitim / %20 test. Bir alan adının bütün linkleri aynı tarafta kalır."""
    kat = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=TOHUM)
    return next(kat.split(tablo, tablo["tip"], tablo["grup"]))


if __name__ == "__main__":
    tablo, adim = hazirla()
    tablo.to_pickle(ISLENMIS)
    print(adim)
    print(tablo["tip"].value_counts())
