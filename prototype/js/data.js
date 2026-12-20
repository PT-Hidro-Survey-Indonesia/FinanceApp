/* =========================================================================
   data.js — Data DUMMY untuk prototipe tampilan (bukan data asli).
   Semua angka hanya ilustrasi untuk demo ke divisi finance.
   ========================================================================= */

window.DEMO = {
  company: "Hidrosurvey.id",
  tagline: "Konsultan Hidrogeologi Spesialis Air Tanah",
  user: { name: "Divisi Finance", role: "Finance Division", initial: "F" },
  periodLabel: "Desember 2026",

  // Kartu ringkasan (KPI) — bulan berjalan
  kpi: {
    pemasukan:  { value: 130000000, delta: +18.2 },
    pengeluaran:{ value: 60000000,  delta: +9.1 },
    saldo:      { value: 325000000, delta: +27.4 },
    selisih:    { value: 70000000,  delta: +12.9 }
  },

  // Grafik batang: alur kas per bulan (IDR)
  months: ["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"],
  pemasukanBulanan:  [45,38,60,85,52,120,30,48,70,95,110,130].map(n => n*1e6),
  pengeluaranBulanan:[20,22,28,35,40,45,18,25,38,42,55,60].map(n => n*1e6),

  // Pie: pendapatan per layanan (IDR)
  layanan: [
    { label: "Deteksi Air Tanah & Rekomendasi Bor", value: 180000000 },
    { label: "Survei Hidrogeologi",                  value: 150000000 },
    { label: "Geolistrik VES & ERT",                 value: 120000000 },
    { label: "Survey Geodesi (Drone/GNSS/TS)",       value: 90000000 },
    { label: "Pengeboran Air Tanah",                 value: 60000000 }
  ],

  // Daftar transaksi contoh (bulan berjalan)
  transaksi: [
    { nomor:"IN-2026-0009",  tanggal:"2026-12-05", tipe:"IN",  kategori:"Jasa Survei Hidrogeologi",        pihak:"PT Air Jernih",         proyek:"Survei Sumur Bor Desa A", metode:"TRANSFER", jumlah:35000000, bukti:2 },
    { nomor:"OUT-2026-0007", tanggal:"2026-12-05", tipe:"OUT", kategori:"Biaya Sewa Peralatan",            pihak:"CV Geoalat",            proyek:"Survei Sumur Bor Desa A", metode:"TUNAI",    jumlah:5000000,  bukti:1 },
    { nomor:"IN-2026-0008",  tanggal:"2026-12-04", tipe:"IN",  kategori:"Jasa Geolistrik VES & ERT",       pihak:"Dinas PU Sleman",       proyek:"Geolistrik Kawasan B",    metode:"TRANSFER", jumlah:48000000, bukti:3 },
    { nomor:"OUT-2026-0006", tanggal:"2026-12-03", tipe:"OUT", kategori:"Biaya Transportasi & Akomodasi",  pihak:"—",                     proyek:"Geolistrik Kawasan B",    metode:"TUNAI",    jumlah:3200000,  bukti:1 },
    { nomor:"IN-2026-0007",  tanggal:"2026-12-02", tipe:"IN",  kategori:"Jasa Deteksi Air Tanah",          pihak:"Bapak Ahmad Fauzi",     proyek:"Deteksi Titik Bor",       metode:"TRANSFER", jumlah:12000000, bukti:1 },
    { nomor:"OUT-2026-0005", tanggal:"2026-12-02", tipe:"OUT", kategori:"Biaya Tenaga Ahli & Surveyor",    pihak:"Tim Surveyor",          proyek:"Deteksi Titik Bor",       metode:"TRANSFER", jumlah:4500000,  bukti:0 },
    { nomor:"IN-2026-0006",  tanggal:"2026-12-01", tipe:"IN",  kategori:"Jasa Survey Geodesi (Drone)",     pihak:"PT Bumi Lestari",       proyek:"Pemetaan Drone Blok C",   metode:"TRANSFER", jumlah:27000000, bukti:2 },
    { nomor:"OUT-2026-0004", tanggal:"2026-12-01", tipe:"OUT", kategori:"Biaya Laboratorium & Analisis",   pihak:"Lab Hidrokimia UGM",    proyek:"Uji Kualitas Air",        metode:"TRANSFER", jumlah:2800000,  bukti:1 }
  ]
};
