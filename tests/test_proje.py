"""Çalıştırma:  python -m unittest"""
import unittest

import pandas as pd

from app import app
from src.ozellikler import OZELLIKLER, ozellik_cikar, parcala, temizle
from src.veri import PHISHSTORM_BAS, PHISHSTORM_ORTA, etiket_duzelt


def oz(url):
    return dict(zip(OZELLIKLER, ozellik_cikar(temizle(url))))


class Temizlik(unittest.TestCase):
    def test_onek_sonucu_degistirmez(self):
        for u in ("http://www.site.com/a", "https://site.com/a", "SITE.com/a/", "site.com:443/a"):
            self.assertEqual(temizle(u), "site.com/a")

    def test_parcala(self):
        p = parcala("paypal.com.giris.sahte.com.tr/a?b=1")
        self.assertEqual((p["kayitli"], p["alt"], p["yol"], p["sorgu"]),
                         ("sahte.com.tr", "paypal.com.giris", "/a", "b=1"))


class Ozellikler(unittest.TestCase):
    def test_ip_port(self):
        o = oz("http://192.0.2.1:8080/x.exe")
        self.assertEqual((o["ip_adresi"], o["port_var"], o["zararli_uzanti"]), (1, 1, 1))

    def test_marka(self):
        self.assertEqual(oz("paypal.com/signin")["marka_taklidi"], 0)
        self.assertEqual(oz("paypal.sahte.com")["marka_taklidi"], 1)


class Etiket(unittest.TestCase):
    def test_ters_etiketler(self):
        t = ["malware"] * 651_191
        t[10] = t[PHISHSTORM_BAS] = "benign"
        t[11] = t[PHISHSTORM_ORTA] = "phishing"
        y = etiket_duzelt(pd.DataFrame({"url": "a", "type": t}))["type"]
        self.assertEqual([y[10], y[PHISHSTORM_BAS], y[11], y[PHISHSTORM_ORTA]],
                         ["benign", "phishing", "phishing", "benign"])


class Web(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def kontrol(self, url):
        return self.c.post("/api/kontrol", json={"url": url})

    def test_sayfalar(self):
        for y in ("/", "/model", "/grafik/karisiklik_matrisi.png"):
            r = self.c.get(y)
            self.assertEqual(r.status_code, 200)
            r.close()

    def test_tahmin(self):
        r = self.kontrol("http://192.0.2.44:48211/bins/arm7").get_json()
        self.assertEqual(r["sinif"], "malware")
        self.assertAlmostEqual(sum(r["olasiliklar"].values()), 1, places=2)
        self.assertEqual(self.kontrol("en.wikipedia.org/wiki/Machine_learning").get_json()["sinif"], "benign")

    def test_taklit_kuraldan_yararlanamaz(self):
        self.assertNotEqual(self.kontrol("paypal.com.account-login.example.tk/signin").get_json()["durum"], "bilinen")

    def test_hatali_girdi(self):
        for u in ("", "   ", "merhaba", "iki link.com", "a.com/" + "x" * 3000, None, 5):
            self.assertEqual(self.kontrol(u).status_code, 400, u)
        self.assertEqual(self.c.post("/api/kontrol", data="bozuk").status_code, 400)
