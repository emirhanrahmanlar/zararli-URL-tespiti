"""sonuclar/*.json dosyalarından rapor ve web sayfası grafiklerini çizer.

Çalıştırma:  python -m src.grafikler
"""
import ast
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.egitim import SINIFLAR
from src.ozellikler import OZELLIK_ADLARI
from src.veri import ISLENMIS, KOK

CIKTI = KOK / "sonuclar/grafikler"
KOYU, SOLUK, ACIK, MAVI = "#182542", "#55617c", "#b9c5dc", "#2a5bd7"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "text.color": KOYU, "axes.labelcolor": SOLUK,
    "xtick.color": SOLUK, "ytick.color": KOYU, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": ACIK, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlesize": 13, "axes.titlepad": 14, "figure.facecolor": "white",
})


def kaydet(fig, ad):
    fig.savefig(CIKTI / ad, dpi=160, bbox_inches="tight")
    plt.close(fig)


def tr(v, n=3):
    return f"{v:.{n}f}".replace(".", ",")


def karsilastirma(m):
    s = sorted(m["modeller"].items(), key=lambda t: t[1]["f1_macro"])
    fig, ax = plt.subplots(figsize=(8, 2.9))
    d = [v["f1_macro"] for _, v in s]
    c = ax.barh([a for a, _ in s], d, color=[MAVI if a == m["kazanan"] else ACIK for a, _ in s], height=.6)
    ax.bar_label(c, [tr(v) for v in d], padding=5, color=KOYU, fontweight="bold")
    ax.set(xlim=(0, 1.08), title="Test setinde makro F1")
    ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False)
    kaydet(fig, "model_karsilastirma.png")


def karisiklik(m):
    k = np.array(m["modeller"][m["kazanan"]]["karisiklik"])
    o = k / k.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(6.6, 5.2))
    ax.imshow(o, cmap="Blues", vmin=0, vmax=1)
    for i in range(4):
        for j in range(4):
            ax.text(j, i, f"%{tr(o[i, j] * 100, 1)}\n" + f"{k[i, j]:,}".replace(",", "."),
                    ha="center", va="center", color="white" if o[i, j] > .55 else KOYU)
    ax.set_xticks(range(4), SINIFLAR); ax.set_yticks(range(4), SINIFLAR)
    ax.set(xlabel="Modelin tahmini", ylabel="Gerçek sınıf", title=f"Karışıklık matrisi ({m['kazanan']})")
    ax.tick_params(length=0); [s.set_visible(False) for s in ax.spines.values()]
    kaydet(fig, "karisiklik_matrisi.png")


def onem(m):
    s = pd.Series(m["onem"]).sort_values().tail(12)
    fig, ax = plt.subplots(figsize=(8, 4.6))
    c = ax.barh([OZELLIK_ADLARI[i] for i in s.index], s.values, color=MAVI, height=.65)
    ax.bar_label(c, [f"%{tr(v * 100, 1)}" for v in s], padding=5, color=KOYU)
    ax.set_title("En önemli 12 özellik"); ax.xaxis.set_visible(False)
    ax.set_xlim(0, s.max() * 1.15); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False)
    kaydet(fig, "ozellik_onemleri.png")


def asiri_ogrenme():
    """Karar ağacında derinlik arttıkça eğitim ve doğrulama skorlarının ayrışması."""
    h = pd.read_csv(KOK / "sonuclar/hiperparametre_aramasi.csv")
    h = h[h.model == "Karar Ağacı"].copy()
    h["p"] = h.params.map(lambda s: ast.literal_eval(s))
    h = h[h.p.map(lambda p: p["criterion"] == "gini" and p["min_samples_leaf"] == 1 and p["class_weight"] is None)]
    x = ["sınırsız" if p["max_depth"] is None else str(p["max_depth"]) for p in h.p]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(x, h.mean_train_score, color=ACIK, lw=2.5, marker="o")
    ax.plot(x, h.mean_test_score, color=MAVI, lw=2.5, marker="o")
    ax.annotate("Eğitim", (len(x) - 1, h.mean_train_score.iloc[-1]), (10, 0), textcoords="offset points", va="center", color=SOLUK)
    ax.annotate("Doğrulama", (len(x) - 1, h.mean_test_score.iloc[-1]), (10, 0), textcoords="offset points", va="center", color=MAVI, fontweight="bold")
    ax.yaxis.set_major_formatter(lambda v, _: tr(v, 2))
    ax.set(xlabel="Ağacın en fazla derinliği", ylabel="Makro F1", title="Karar ağacında aşırı öğrenme")
    kaydet(fig, "asiri_ogrenme.png")


def sinif_dagilimi():
    t = pd.read_pickle(ISLENMIS)["tip"].value_counts().iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 2.7))
    c = ax.barh(t.index, t.values, color=ACIK, height=.6)
    ax.bar_label(c, [f"{n:,}".replace(",", ".") + f"  (%{tr(n / t.sum() * 100, 1)})" for n in t], padding=5)
    ax.set_title("Temizlik sonrası sınıf dağılımı"); ax.xaxis.set_visible(False)
    ax.set_xlim(0, t.max() * 1.25); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False)
    kaydet(fig, "sinif_dagilimi.png")


if __name__ == "__main__":
    CIKTI.mkdir(parents=True, exist_ok=True)
    m = json.loads((KOK / "sonuclar/metrikler.json").read_text(encoding="utf-8"))
    karsilastirma(m); karisiklik(m); onem(m); asiri_ogrenme(); sinif_dagilimi()
