# Zararlı URL tespiti

Bir linkin **güvenli, phishing, malware veya defacement** olduğunu, sayfayı açmadan yalnızca adresin yazılışından tahmin eden makine öğrenmesi projesi ve web uygulaması.

Introduction to Machine Learning dersi dönem projesi. Emirhan Rahmanlar, 1306230077.

![Uygulama ekranı](sonuclar/grafikler/arayuz.png)

## Uygulamayı çalıştırma

Python 3.12 veya üstü gerekir. Eğitilmiş model repoda hazır gelir, veri setini indirmek gerekmez.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python app.py
```

Tarayıcıda http://127.0.0.1:5000 adresini açın.

## Veri seti

[Kaggle: Malicious URLs dataset](https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset), 651.191 etiketli URL.

Veride iki önemli sorun bulundu ve giderildi:

1. **Ters etiketler.** PhishStorm kaynağından gelen 95.913 linkin phishing ve benign etiketleri yer değiştirmiş. Düzeltildi.
2. **Veri sızıntısı.** Defacement linklerinin tamamı `http://` ile başlarken güvenli linklerin yalnızca %8'i böyle başlıyor. Model zararlı linki değil kaynağı öğrenmesin diye `http(s)://` ve `www.` çıkarıldı.

## Sonuçlar

Test setindeki 126.201 linkin alan adları eğitim setinde hiç bulunmuyor.

| Model | Accuracy | Makro precision | Makro recall | Makro F1 |
|---|---|---|---|---|
| Lojistik Regresyon | 0,850 | 0,849 | 0,778 | 0,808 |
| KNN | 0,877 | 0,846 | 0,825 | 0,832 |
| Karar Ağacı | 0,848 | 0,824 | 0,739 | 0,775 |
| **Random Forest** | **0,889** | **0,898** | **0,824** | **0,857** |

Ayrıntılar: [proje raporu](rapor/Proje_Raporu.pdf)

## Modeli yeniden eğitme

`malicious_phish.csv` dosyasını `data/` klasörüne koyduktan sonra:

```bash
python -m src.egitim       # ön işleme, hiperparametre araması, eğitim (2 çekirdekte yaklaşık 40 dk)
python -m src.deney        # veri hatalarının etkisini ölçen deney
python -m src.grafikler    # grafikler
python -m unittest         # testler
```

## Klasörler

| Yol | İçerik |
|---|---|
| `src/ozellikler.py` | URL temizleme ve 32 özelliğin hesaplanması |
| `src/veri.py` | Veri okuma, etiket düzeltme, tekrar temizliği, eğitim/test bölme |
| `src/egitim.py` | Dört model, hiperparametre araması, değerlendirme |
| `src/deney.py` | Ham veri ile düzeltilmiş veri karşılaştırması |
| `src/tahmin.py` | Web uygulamasının kullandığı tahmin ve gerekçe üretimi |
| `app.py`, `templates/`, `static/` | Flask uygulaması ve arayüz |
| `models/` | Eğitilmiş modeller |
| `sonuclar/` | Metrikler, arama sonuçları, grafikler |
| `rapor/` | Proje raporu |

## Sınırlamalar

Model sayfanın içeriğine bakmaz ve phishing linklerinin yaklaşık üçte birini kaçırır. Sonuçlar güvenlik garantisi değildir. Uygulamadaki "bilinen resmi site" listesi modelin parçası değildir ve yukarıdaki skorları etkilemez.

Projenin geliştirilmesinde üretken yapay zeka aracı (Claude) kullanılmıştır.
