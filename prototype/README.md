# Prototipe UI — Hidrosurvey.id Buku Kas

Prototipe tampilan (HTML/CSS/JS statis) untuk mendemokan sistem ke divisi finance,
sejalan dengan desain Figma. **Bukan aplikasi fungsional** — semua angka hanya data
contoh di `js/data.js`.

## Cara membuka
Buka `index.html` langsung di browser (klik dua kali), atau jalankan server statis
agar antar-halaman mulus:

```bash
# dari folder prototype/
python -m http.server 5500
# lalu buka http://127.0.0.1:5500
```

> Grafik memakai Chart.js via CDN, jadi perlu koneksi internet. Tanpa internet,
> tampilan tetap jalan tetapi grafik diganti pesan info.

## Halaman
| File | Isi |
|------|-----|
| `index.html` | Dashboard: KPI, grafik alur kas bulanan, pie per layanan, pie masuk vs keluar |
| `transaksi.html` | Tabel transaksi + filter + pencarian + modal "Catat Transaksi" (dengan area unggah bukti) |
| `laporan.html` | Ringkasan, arus kas bulanan, pendapatan per kategori |

## Struktur
```
prototype/
├─ index.html · transaksi.html · laporan.html
├─ css/style.css        # tema Hidrosurvey (teal/air)
└─ js/
   ├─ data.js           # data DUMMY (ubah di sini)
   ├─ layout.js         # sidebar + topbar bersama
   ├─ charts.js         # konfigurasi Chart.js
   └─ app.js            # render KPI, tabel, modal, format rupiah
```

## Catatan desain
- Warna grafik memakai palet kategorikal yang sudah diuji colorblind-safe.
- Kartu KPI memakai **Saldo Kas** & **Selisih Bulan Ini** (data yang benar-benar ada di
  sistem buku kas), bukan Piutang/Invoice yang masih di luar lingkup. Mudah diganti bila
  finance memutuskan menambah modul faktur.
- Menu **Klien** & **Proyek** masih placeholder (belum ada halamannya).
