const $ = id => document.getElementById(id);
const SINIF = {
  benign:     ["Güvenli",    "Güvenli görünüyor", "Adresin yapısı güvenli linklere benziyor."],
  phishing:   ["Phishing",   "Phishing olabilir", "Bu adres, şifre ya da kart bilgisi çalmak için kurulan sahte sayfalara benziyor."],
  malware:    ["Malware",    "Zararlı yazılım içerebilir", "Bu adres, zararlı dosya dağıtan linklere benziyor. Açma ve dosya indirme."],
  defacement: ["Defacement", "Site ele geçirilmiş olabilir", "Bu adres, içeriği izinsiz değiştirilmiş sitelerin linklerine benziyor."],
  kararsiz:   ["", "Emin değilim", "Güvenli olması en güçlü tek ihtimal, ama zararlı olma ihtimallerinin toplamı daha yüksek. Dikkatli ol."],
  bilinen:    ["", "Bilinen bir resmi site", "Model bu adresin yazılışını riskli buldu, ama adres bilinen resmi siteler arasında. Bu sonucu model değil, uygulamadaki liste belirledi."],
};
const yuzde = v => "%" + (v * 100).toLocaleString("tr-TR", {maximumFractionDigits: 1});

// Kullanıcının yapıştırdığı metin her zaman textContent ile yazılır, HTML olarak işlenmez (XSS önlemi)
function oge(ad, metin, sinif) {
  const e = document.createElement(ad);
  if (metin !== undefined) e.textContent = metin;
  if (sinif) e.className = sinif;
  return e;
}

function goster(r) {
  const [, baslik, aciklama] = SINIF[r.durum], p = r.parcalar;
  $("sonuc").className = "sonuc " + r.durum;
  $("detay").className = "sar detay " + r.durum;
  $("karar").textContent = baslik;
  $("aciklama").textContent = aciklama;
  $("link").replaceChildren(
    p.alt ? p.alt + "." : "", oge("strong", p.kayitli),
    (p.port ? ":" + p.port : "") + p.yol + (p.sorgu ? "?" + p.sorgu : ""));
  $("sahip").textContent = p.ip
    ? "Vurgulanan kısım bir IP adresi. Güvenilir siteler genellikle alan adı kullanır."
    : "Bu linkin gerçek sahibi vurgulanan alan adıdır. Geri kalanını site sahibi istediği gibi yazabilir.";
  $("olas").replaceChildren(...Object.entries(r.olasiliklar).sort((a, b) => b[1] - a[1]).flatMap(([s, v]) => {
    const iz = oge("div", undefined, "iz"), dolu = oge("i");
    dolu.style.width = v * 100 + "%"; iz.append(dolu);
    return [oge("dt", SINIF[s][0]), iz, oge("dd", yuzde(v))];
  }));
  $("neden").replaceChildren(...r.nedenler.map(n => {
    const tr = oge("tr"), art = n.etki > 0;
    tr.append(oge("td", n.ad), oge("td", n.deger), oge("td", n.tipik),
      oge("td", (art ? "+" : "−") + Math.abs(n.etki).toLocaleString("tr-TR") + " puan", "sag " + (art ? "art" : "aza")));
    return tr;
  }));
  if (!r.nedenler.length) {
    const tr = oge("tr"), td = oge("td", "Tek başına öne çıkan bir özellik yok.");
    td.colSpan = 4; tr.append(td); $("neden").append(tr);
  }
  $("sonuc").hidden = $("detay").hidden = false;
}

async function kontrol() {
  $("hata").textContent = ""; $("gonder").disabled = true;
  try {
    const y = await fetch("/api/kontrol", {method: "POST", headers: {"Content-Type": "application/json"},
                                           body: JSON.stringify({url: $("url").value})});
    const r = await y.json();
    if (!y.ok) { $("hata").textContent = r.hata; $("sonuc").hidden = $("detay").hidden = true; return; }
    goster(r);
  } catch {
    $("hata").textContent = "Sunucuya ulaşılamadı. Uygulamanın çalıştığından emin olup yeniden dene.";
  } finally { $("gonder").disabled = false; }
}
$("form").addEventListener("submit", e => { e.preventDefault(); kontrol(); });
document.querySelectorAll("[data-url]").forEach(b =>
  b.addEventListener("click", () => { $("url").value = b.dataset.url; kontrol(); }));
