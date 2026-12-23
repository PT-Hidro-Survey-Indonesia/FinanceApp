<?php

namespace Database\Seeders;

use App\Models\Client;
use App\Models\Project;
use Illuminate\Database\Seeder;

/**
 * Proyek contoh (dummy) agar portal dokumentasi bisa langsung dicoba.
 * PRJ-2026-0001 sengaja dibuat pertama supaya cocok dengan contoh di /docs.
 * Dijalankan setelah ClientSeeder (butuh client_id).
 */
class ProjectSeeder extends Seeder
{
    public function run(): void
    {
        // Petakan kode klien -> id, supaya relasi tetap benar walau id berubah.
        $clientId = fn (string $code) => Client::where('code', $code)->value('id');

        $projects = [
            [
                'code' => 'PRJ-2026-0001', 'name' => 'Survei Geolistrik Air Tanah - Kab. Bandung',
                'client_id' => $clientId('CLT-0001'), 'status' => 'AKTIF',
                'start_date' => '2026-12-01', 'end_date' => '2027-02-28',
                'location' => 'Soreang, Kab. Bandung, Jawa Barat', 'contract_value' => 150000000,
                'description' => 'Pemetaan potensi air tanah untuk sumur bor produksi.',
            ],
            [
                'code' => 'PRJ-2026-0002', 'name' => 'Studi Hidrogeologi Kawasan Industri',
                'client_id' => $clientId('CLT-0002'), 'status' => 'AKTIF',
                'start_date' => '2026-11-15', 'end_date' => '2027-01-31',
                'location' => 'Kawasan Industri, Kab. Bandung', 'contract_value' => 95000000,
                'description' => 'Kajian ketersediaan air tanah untuk izin pemanfaatan.',
            ],
            [
                'code' => 'PRJ-2026-0003', 'name' => 'Deteksi Titik Bor Sumur Rumah Tinggal',
                'client_id' => $clientId('CLT-0003'), 'status' => 'SELESAI',
                'start_date' => '2026-10-05', 'end_date' => '2026-10-12',
                'location' => 'Sleman, DI Yogyakarta', 'contract_value' => 7500000,
                'description' => 'Rekomendasi kedalaman & titik pengeboran.',
            ],
        ];

        foreach ($projects as $p) {
            Project::updateOrCreate(['code' => $p['code']], $p);
        }
    }
}
