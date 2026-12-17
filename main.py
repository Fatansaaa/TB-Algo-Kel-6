import os, sqlite3
from flask import Flask, request, jsonify, g

app = Flask(__name__, static_folder="static", static_url_path="")
DB = "bioskop.db"
ADMIN_KEY = os.environ.get("ADMIN_KEY", "dapur123")  # ganti di produksi
STATUS = ["Diterima", "Disiapkan", "Diantar", "Selesai"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS menu(id INTEGER PRIMARY KEY, nama TEXT, kategori TEXT,
  harga INTEGER, stok INTEGER);
CREATE TABLE IF NOT EXISTS pesanan(id INTEGER PRIMARY KEY, nama TEXT, studio INTEGER,
  kursi TEXT, total INTEGER, status TEXT, waktu TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS item(pesanan_id INTEGER, menu_id INTEGER, qty INTEGER, harga INTEGER);
"""
AWAL = [("Popcorn Caramel","Makanan",40000,50), ("Popcorn Asin","Makanan",35000,50),
        ("Nachos Keju","Makanan",38000,30), ("Hotdog","Makanan",32000,30),
        ("Cola","Minuman",20000,100), ("Es Teh","Minuman",15000,100),
        ("Air Mineral","Minuman",10000,100), ("Paket Berdua","Paket",90000,20)]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB, timeout=10)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def tutup(_):
    if "db" in g: g.db.close()

def init_db():
    with sqlite3.connect(DB) as c:
        c.executescript(SCHEMA)
        if not c.execute("SELECT 1 FROM menu").fetchone():
            c.executemany("INSERT INTO menu(nama,kategori,harga,stok) VALUES(?,?,?,?)", AWAL)

def error(pesan, kode=400):
    return jsonify(error=pesan), kode

@app.get("/")
def index():
    return app.send_static_file("index.html")

@app.get("/dapur")
def dapur():
    return app.send_static_file("dapur.html")

@app.get("/api/menu")
def menu():
    return jsonify([dict(r) for r in db().execute("SELECT * FROM menu ORDER BY id")])

@app.post("/api/pesanan")
def buat_pesanan():
    d = request.get_json(silent=True)
    try:
        nama = str(d["nama"]).strip()[:50]
        studio = int(d["studio"])
        kursi = str(d["kursi"]).strip().upper()[:4]
        items = {int(i["id"]): int(i["qty"]) for i in d["items"]}
    except (KeyError, TypeError, ValueError):
        return error("Data pesanan tidak lengkap.")
    if not nama or not kursi or not 1 <= studio <= 10:
        return error("Isi nama, studio (1-10), dan nomor kursi.")
    if not items or any(not 1 <= q <= 20 for q in items.values()):
        return error("Jumlah tiap menu harus 1 sampai 20.")

    c = db()
    with c:  # transaksi: semua berhasil atau semua dibatalkan
        total, rincian = 0, []
        for mid, qty in items.items():
            cur = c.execute("UPDATE menu SET stok=stok-? WHERE id=? AND stok>=?", (qty, mid, qty))
            if cur.rowcount == 0:
                c.rollback()
                return error("Stok tidak cukup. Kurangi jumlah pesanan.", 409)
            harga = c.execute("SELECT harga FROM menu WHERE id=?", (mid,)).fetchone()[0]
            total += harga * qty  # harga selalu dari server
            rincian.append((mid, qty, harga))
        pid = c.execute("INSERT INTO pesanan(nama,studio,kursi,total,status) VALUES(?,?,?,?,?)",
                        (nama, studio, kursi, total, STATUS[0])).lastrowid
        c.executemany("INSERT INTO item VALUES(?,?,?,?)", [(pid, *r) for r in rincian])
    return jsonify(id=pid, total=total, status=STATUS[0]), 201

def admin():
    return request.headers.get("X-Admin-Key") == ADMIN_KEY

@app.get("/api/pesanan")
def daftar_pesanan():
    if not admin(): return error("Kunci dapur salah.", 401)
    hasil = []
    for p in db().execute("SELECT * FROM pesanan WHERE status!='Selesai' ORDER BY id"):
        rows = db().execute("""SELECT m.nama, i.qty FROM item i JOIN menu m ON m.id=i.menu_id
                               WHERE i.pesanan_id=?""", (p["id"],))
        hasil.append({**dict(p), "items": [dict(r) for r in rows]})
    return jsonify(hasil)

@app.post("/api/pesanan/<int:pid>/lanjut")
def lanjut(pid):
    if not admin(): return error("Kunci dapur salah.", 401)
    c = db()
    p = c.execute("SELECT status FROM pesanan WHERE id=?", (pid,)).fetchone()
    if not p: return error("Pesanan tidak ditemukan.", 404)
    baru = STATUS[min(STATUS.index(p["status"]) + 1, len(STATUS) - 1)]
    with c:
        c.execute("UPDATE pesanan SET status=? WHERE id=?", (baru, pid))
    return jsonify(status=baru)

@app.get("/api/pesanan/<int:pid>/status")
def status(pid):
    p = db().execute("SELECT status FROM pesanan WHERE id=?", (pid,)).fetchone()
    return jsonify(status=p["status"]) if p else error("Pesanan tidak ditemukan.", 404)

init_db()

if __name__ == "__main__":
    app.run(debug=False, port=5000)