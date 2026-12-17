const rp = n => "Rp" + n.toLocaleString("id-ID");
const $ = s => document.querySelector(s);
let menu = [], keranjang = {}, timer;

function el(tag, teks = "", cls = "") {
  const e = document.createElement(tag);
  e.textContent = teks; e.className = cls;
  return e;
}
function tombol(teks, aksi, mati = false) {
  const b = el("button", teks);
  b.type = "button"; b.disabled = mati; b.onclick = aksi;
  return b;
}
function ubah(id, n) {
  keranjang[id] = (keranjang[id] || 0) + n;
  if (keranjang[id] <= 0) delete keranjang[id];
  render();
}
function render() {
  $("#menu").replaceChildren(...menu.map(m => {
    const k = el("div", "", "kartu");
    const q = keranjang[m.id] || 0;
    k.append(el("h3", m.nama), el("p", `${rp(m.harga)} (stok ${m.stok})`),
      tombol("Tambah", () => ubah(m.id, 1), q >= Math.min(m.stok, 20)));
    return k;
  }));
  let total = 0;
  const baris = Object.entries(keranjang).map(([id, q]) => {
    const m = menu.find(x => x.id == id);
    total += m.harga * q;
    const p = el("p", `${m.nama} x ${q} = ${rp(m.harga * q)} `);
    p.append(tombol("Kurangi", () => ubah(id, -1)));
    return p;
  });
  $("#keranjang").replaceChildren(...(baris.length ? baris : [el("p", "Pilih menu dulu.")]),
    el("strong", "Total: " + rp(total)));
}
async function muatMenu() {
  menu = await (await fetch("/api/menu")).json();
  render();
}
function pantau(id) {
  clearInterval(timer);
  timer = setInterval(async () => {
    const r = await fetch(`/api/pesanan/${id}/status`);
    if (!r.ok) return;
    const { status } = await r.json();
    $("#info").textContent = `Pesanan #${id}: ${status}`;
    if (status === "Selesai") clearInterval(timer);
  }, 4000);
}
$("#form").onsubmit = async e => {
  e.preventDefault();
  const items = Object.entries(keranjang).map(([id, qty]) => ({ id: +id, qty }));
  if (!items.length) return $("#info").textContent = "Keranjang masih kosong.";
  const kirim = e.target.querySelector("button");
  kirim.disabled = true;
  try {
    const data = Object.fromEntries(new FormData(e.target));
    const r = await fetch("/api/pesanan", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...data, items })
    });
    const h = await r.json();
    if (!r.ok) $("#info").textContent = h.error;
    else {
      keranjang = {};
      $("#info").textContent = `Pesanan #${h.id} diterima. Bayar ${rp(h.total)} saat diantar.`;
      pantau(h.id);
    }
    await muatMenu();
  } catch {
    $("#info").textContent = "Server tidak terhubung. Coba lagi.";
  } finally { kirim.disabled = false; }
};
muatMenu();