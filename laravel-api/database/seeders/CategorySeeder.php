<?php

namespace Database\Seeders;

use App\Models\Category;
use Illuminate\Database\Seeder;

/**
 * Kategori default — hasil penyederhanaan Chart of Accounts milik tim finance
 * menjadi daftar kategori Pemasukan/Pengeluaran yang mudah dipakai.
 */
class CategorySeeder extends Seeder
{
    public function run(): void
    {
        $income = [
            'Jasa Deteksi Air Tanah & Rekomendasi Bor',
            'Jasa Survei Hidrogeologi',
            'Jasa Geolistrik VES & ERT',
            'Jasa Uji Kualitas Air & Hidrogeokimia',
            'Jasa Pemodelan Air Tanah',
            'Jasa GIS & Pemetaan',
            'Jasa Survey Geodesi (Drone/GNSS/TS)',
            'Jasa Pendampingan Pengeboran',
            'Pendapatan Lainnya',
        ];

        $expense = [
            'Biaya Survei & Observasi Lapangan',
            'Biaya Sewa Peralatan',
            'Biaya Transportasi & Akomodasi Lapangan',
            'Biaya Tenaga Ahli & Surveyor',
            'Biaya Laboratorium & Analisis',
            'Biaya Software & Lisensi GIS',
            'Biaya Bahan & Material Lapangan',
            'Beban Gaji & Tunjangan Tim',
            'Beban Sewa Kantor',
            'Beban Listrik & Air',
            'Beban Internet & Komunikasi',
            'Beban ATK & Perlengkapan Kantor',
            'Beban Pemasaran & Promosi',
            'Beban Administrasi & Legalitas',
            'Beban Lainnya',
        ];

        foreach ($income as $name) {
            Category::firstOrCreate(['name' => $name, 'type' => 'IN']);
        }
        foreach ($expense as $name) {
            Category::firstOrCreate(['name' => $name, 'type' => 'OUT']);
        }
    }
}
