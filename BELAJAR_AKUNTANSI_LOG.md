# Jurnal Belajar Akuntansi (Log Transaksi Simulasi)
Halaman ini dirancang untuk membantu Anda memahami logika di balik setiap transaksi yang dilakukan oleh sistem simulasi otomatis. Di sini kita akan membahas situasi riil, cara mengisinya, dan bahasa akuntansi yang digunakan.

## Konsep Dasar (Untuk Pemula)
*   **Aset (Harta)**: Jika bertambah di **DEBIT**, jika berkurang di **KREDIT**.
*   **Kewajiban (Utang)** & **Ekuitas (Modal)**: Jika bertambah di **KREDIT**, jika berkurang di **DEBIT**.
*   **Pendapatan**: Jika bertambah di **KREDIT**.
*   **Beban (Biaya)**: Jika bertambah di **DEBIT**.

---

## Histori Pembelajaran Transaksi

| Tanggal | Situasi Bisnis | Logika Akuntansi (Debit/Kredit) | Penjelasan Sederhana |
| :--- | :--- | :--- | :--- |
| 2026-05-01 | Mengirim tagihan (Faktur) ke Klien Simulasi 2927 | (D) Piutang Klien, (K) Pendapatan Jasa | Kita memberikan jasa, jadi pendapatan bertambah (Kredit). Klien belum bayar, jadi hak tagih/piutang kita bertambah (Debit). |
| 2026-05-01 | Menerima DP 25% via BCA | (D) Bank BCA, (K) Piutang Klien | Uang masuk ke bank (Aset bertambah = Debit). Karena sudah bayar sebagian, hak tagih/piutang kita ke klien berkurang (Kredit). |
| 2026-05-01 | Menerima pembayaran Termin 1 via Mandiri | (D) Bank Mandiri, (K) Piutang Klien | Prinsipnya sama dengan DP. Aset bank bertambah (Debit) dan piutang berkurang (Kredit). |
| 2026-05-01 | Membayar biaya operasional lapangan | (D) Beban Ops, (K) Kas | Kita mengeluarkan uang (Aset berkurang = Kredit) untuk membiayai operasional (Beban bertambah = Debit). |
