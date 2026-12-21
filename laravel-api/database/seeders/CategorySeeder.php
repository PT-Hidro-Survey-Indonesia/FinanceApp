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
        // Kode unik per jenis kategori (stabil walau nama diubah).
        // Pemasukan diawali INC-, pengeluaran diawali EXP-.
        $income = [
            'INC-DETEKSI'    => 'Jasa Deteksi Air Tanah & Rekomendasi Bor',
            'INC-HIDROGEO'   => 'Jasa Survei Hidrogeologi',
            'INC-GEOLISTRIK' => 'Jasa Geolistrik VES & ERT',
            'INC-UJIAIR'     => 'Jasa Uji Kualitas Air & Hidrogeokimia',
            'INC-PEMODELAN'  => 'Jasa Pemodelan Air Tanah',
            'INC-GIS'        => 'Jasa GIS & Pemetaan',
            'INC-GEODESI'    => 'Jasa Survey Geodesi (Drone/GNSS/TS)',
            'INC-BOR'        => 'Jasa Pendampingan Pengeboran',
            'INC-LAIN'       => 'Pendapatan Lainnya',
        ];

        $expense = [
            'EXP-SURVEI'      => 'Biaya Survei & Observasi Lapangan',
            'EXP-SEWA-ALAT'   => 'Biaya Sewa Peralatan',
            'EXP-TRANSPORT'   => 'Biaya Transportasi & Akomodasi Lapangan',
            'EXP-TENAGA-AHLI' => 'Biaya Tenaga Ahli & Surveyor',
            'EXP-LAB'         => 'Biaya Laboratorium & Analisis',
            'EXP-SOFTWARE'    => 'Biaya Software & Lisensi GIS',
            'EXP-MATERIAL'    => 'Biaya Bahan & Material Lapangan',
            'EXP-GAJI'        => 'Beban Gaji & Tunjangan Tim',
            'EXP-SEWA-KANTOR' => 'Beban Sewa Kantor',
            'EXP-UTILITAS'    => 'Beban Listrik & Air',
            'EXP-INTERNET'    => 'Beban Internet & Komunikasi',
            'EXP-ATK'         => 'Beban ATK & Perlengkapan Kantor',
            'EXP-PEMASARAN'   => 'Beban Pemasaran & Promosi',
            'EXP-ADMIN'       => 'Beban Administrasi & Legalitas',
            'EXP-LAIN'        => 'Beban Lainnya',
        ];

        foreach ($income as $code => $name) {
            Category::updateOrCreate(
                ['name' => $name, 'type' => 'IN'],
                ['code' => $code]
            );
        }
        foreach ($expense as $code => $name) {
            Category::updateOrCreate(
                ['name' => $name, 'type' => 'OUT'],
                ['code' => $code]
            );
        }
    }
}
