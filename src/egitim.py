"""Dört modeli eğitir, hiperparametrelerini arar, test setinde karşılaştırır.

Çalıştırma:  python -m src.egitim
"""
import json
import time
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             f1_score, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from src.ozellikler import OZELLIKLER
from src.veri import ISLENMIS, KOK, TOHUM, bol, hazirla

SINIFLAR = ["benign", "defacement", "malware", "phishing"]
ARAMA_BOYUTU = 60_000      # hiperparametre araması eğitim setinin bu kadarlık örneğinde yapılır


def olcekli(model):
    """log(1+x) -> standartlaştırma -> model. Uzaklık/katsayı tabanlı modeller için gerekli."""
    return make_pipeline(FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
                         StandardScaler(), model)


def modeller() -> dict:
    """Her model için (başlangıç modeli, denenecek hiperparametreler)."""
    return {
        "Lojistik Regresyon": (
            olcekli(LogisticRegression(max_iter=1000)),
            {"logisticregression__C": [0.01, 0.1, 1, 10],
             "logisticregression__class_weight": [None, "balanced"]},
        ),
        "KNN": (
            olcekli(KNeighborsClassifier()),
            {"kneighborsclassifier__n_neighbors": [3, 5, 11, 21],
             "kneighborsclassifier__weights": ["uniform", "distance"],
             "kneighborsclassifier__p": [1, 2]},
        ),
        "Karar Ağacı": (
            DecisionTreeClassifier(random_state=TOHUM),
            {"criterion": ["gini", "entropy"],
             "max_depth": [5, 10, 15, 20, None],
             "min_samples_leaf": [1, 5, 20],
             "class_weight": [None, "balanced"]},
        ),
        "Random Forest": (
            RandomForestClassifier(n_estimators=100, random_state=TOHUM, n_jobs=1),
            {"max_depth": [15, 25, None],
             "min_samples_leaf": [1, 3, 10],
             "max_features": ["sqrt", 0.4],
             "class_weight": [None, "balanced_subsample"]},
        ),
    }


def olc(y, tahmin, olasilik) -> dict:
    return {
        "accuracy": accuracy_score(y, tahmin),
        "precision_macro": precision_score(y, tahmin, average="macro"),
        "recall_macro": recall_score(y, tahmin, average="macro"),
        "f1_macro": f1_score(y, tahmin, average="macro"),
        "roc_auc_macro": roc_auc_score(y, olasilik, multi_class="ovr", average="macro",
                                       labels=SINIFLAR),
    }


def main():
    warnings.filterwarnings("ignore", category=FutureWarning)
    ozet = KOK / "sonuclar/on_isleme.json"
    if ISLENMIS.exists() and ozet.exists():
        tablo = pd.read_pickle(ISLENMIS)
    else:
        tablo, adim = hazirla()
        tablo.to_pickle(ISLENMIS)
        ozet.write_text(json.dumps(adim, indent=2), encoding="utf-8")

    egitim, test = bol(tablo)
    X, y, grup = tablo[OZELLIKLER], tablo["tip"], tablo["grup"]
    Xe, ye, ge, Xt, yt = X.iloc[egitim], y.iloc[egitim], grup.iloc[egitim], X.iloc[test], y.iloc[test]
    print(f"eğitim {len(Xe):,}  test {len(Xt):,}", flush=True)

    # Arama için eğitim setinden sınıf oranını koruyan örnek
    orn = ye.groupby(ye).sample(frac=ARAMA_BOYUTU / len(ye), random_state=TOHUM).index
    cv = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=TOHUM)

    sonuc, aramalar, egitilen = {}, [], {}
    for ad, (model, izgara) in modeller().items():
        t = time.time()
        ara = GridSearchCV(model, izgara, scoring="f1_macro", cv=cv, n_jobs=-1,
                           return_train_score=True, refit=False)
        ara.fit(X.loc[orn], y.loc[orn], groups=grup.loc[orn])
        r = pd.DataFrame(ara.cv_results_)[["params", "mean_train_score", "mean_test_score",
                                           "std_test_score"]]
        r.insert(0, "model", ad)
        aramalar.append(r)
        arama_sn = time.time() - t

        # En iyi ayarla tüm eğitim setinde yeniden eğit
        en_iyi = model.set_params(**ara.best_params_)
        if ad == "Random Forest":
            en_iyi.set_params(n_jobs=-1)
        t = time.time()
        en_iyi.fit(Xe, ye)
        egitim_sn = time.time() - t
        t = time.time()
        olas = en_iyi.predict_proba(Xt)
        tahmin = en_iyi.classes_[olas.argmax(1)]
        tahmin_sn = time.time() - t
        # Aşırı öğrenme kontrolü: eğitim skoru (KNN yavaş olduğu için örnek üzerinde)
        ek = Xe.sample(50_000, random_state=TOHUM).index
        sonuc[ad] = olc(yt, tahmin, olas) | {
            "f1_egitim": f1_score(y.loc[ek], en_iyi.predict(X.loc[ek]), average="macro"),
            "cv_f1": ara.best_score_, "en_iyi_parametreler": ara.best_params_,
            "deneme_sayisi": len(r), "arama_sn": arama_sn, "egitim_sn": egitim_sn,
            "tahmin_sn": tahmin_sn,
            "rapor": classification_report(yt, tahmin, output_dict=True),
            "karisiklik": confusion_matrix(yt, tahmin, labels=SINIFLAR).tolist(),
        }
        egitilen[ad] = en_iyi
        s = sonuc[ad]
        print(f"{ad}: test F1={s['f1_macro']:.4f} acc={s['accuracy']:.4f} eğitim F1={s['f1_egitim']:.4f} "
              f"cv={s['cv_f1']:.4f} {ara.best_params_} arama {arama_sn:.0f}s eğitim {egitim_sn:.0f}s "
              f"tahmin {tahmin_sn:.0f}s", flush=True)

    pd.concat(aramalar).to_csv(KOK / "sonuclar/hiperparametre_aramasi.csv", index=False)
    kazanan = max(sonuc, key=lambda a: sonuc[a]["cv_f1"])     # seçim CV ile, test ile değil
    model = egitilen[kazanan]
    if hasattr(model, "feature_importances_"):
        onem = dict(zip(OZELLIKLER, map(float, model.feature_importances_)))
    else:
        onem = {}
    if hasattr(model, "n_jobs"):
        model.set_params(n_jobs=1)          # web uygulamasında tek istek için daha hızlı
    joblib.dump({
        "model": model, "ad": kazanan, "ozellikler": OZELLIKLER, "siniflar": list(model.classes_),
        "tipik": Xe[ye == "benign"].median().to_dict(), "onem": onem,
    }, KOK / "models/model.joblib", compress=("xz", 9))
    joblib.dump(egitilen["Karar Ağacı"], KOK / "models/karar_agaci.joblib", compress=3)
    (KOK / "sonuclar/metrikler.json").write_text(json.dumps(
        {"kazanan": kazanan, "egitim_boyutu": len(Xe), "test_boyutu": len(Xt),
         "test_dagilimi": yt.value_counts().to_dict(), "arama_boyutu": len(orn),
         "onem": onem, "modeller": sonuc}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Kazanan:", kazanan)


if __name__ == "__main__":
    main()
