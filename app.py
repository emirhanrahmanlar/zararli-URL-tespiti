"""Flask web uygulaması.  Çalıştırma:  python app.py  ->  http://127.0.0.1:5000"""
import json

from flask import Flask, jsonify, render_template, request, send_from_directory

from src.ozellikler import OZELLIK_ADLARI, parcala, temizle
from src.tahmin import incele, paket
from src.veri import KOK

app = Flask(__name__)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
EN_UZUN_URL = 2048


def girdi_hatasi(url) -> str | None:
    """Geçersiz girdi için kullanıcıya gösterilecek mesaj; girdi uygunsa None."""
    if not isinstance(url, str) or not url.strip():
        return "Kontrol etmek için bir link yapıştır."
    if len(url) > EN_UZUN_URL:
        return f"Link çok uzun. En fazla {EN_UZUN_URL} karakter girilebilir."
    if len(url.split()) > 1:
        return "Tek seferde bir link girilebilir. Boşlukları silip yeniden dene."
    p = parcala(temizle(url))
    if not p["ip"] and (not p["uzanti"] or not p["ad"]):
        return "Bu bir link gibi görünmüyor. Örnek biçim: site.com/sayfa"
    return None


@app.get("/")
def anasayfa():
    return render_template("index.html")


@app.post("/api/kontrol")
def kontrol():
    veri = request.get_json(silent=True)
    url = veri.get("url") if isinstance(veri, dict) else None
    hata = girdi_hatasi(url)
    if hata:
        return jsonify(hata=hata), 400
    return jsonify(incele(url))


@app.get("/model")
def model_sayfasi():
    m = json.loads((KOK / "sonuclar/metrikler.json").read_text(encoding="utf-8"))
    onem = sorted(m["onem"].items(), key=lambda t: -t[1])[:10]
    return render_template("model.html", m=m, onem=[(OZELLIK_ADLARI[k], v) for k, v in onem])


@app.get("/grafik/<path:ad>")
def grafik(ad):
    return send_from_directory(KOK / "sonuclar/grafikler", ad)


if __name__ == "__main__":
    paket()                      # modeli açılışta yükle, ilk istek beklemesin
    app.run(host="127.0.0.1", port=5000, debug=False)
