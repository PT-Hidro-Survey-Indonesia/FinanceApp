<?php

namespace Database\Seeders;

use App\Models\Client;
use Illuminate\Database\Seeder;

/**
 * Klien contoh (dummy) agar portal dokumentasi bisa langsung dicoba.
 * CLT-0001 sengaja dibuat pertama supaya cocok dengan contoh di /docs.
 */
class ClientSeeder extends Seeder
{
    public function run(): void
    {
        $clients = [
            [
                'code' => 'CLT-0001', 'name' => 'PT Air Jernih Nusantara', 'type' => 'KORPORAT',
                'contact_person' => 'Budi Santoso', 'phone' => '081234567890',
                'email' => 'procurement@airjernih.co.id', 'address' => 'Jl. Sudirman No. 10, Jakarta Pusat',
                'npwp' => '01.234.567.8-901.000', 'is_active' => true,
            ],
            [
                'code' => 'CLT-0002', 'name' => 'Dinas PUPR Kabupaten Bandung', 'type' => 'PEMERINTAH',
                'contact_person' => 'Siti Rahmawati', 'phone' => '082198765432',
                'email' => 'pupr@bandungkab.go.id', 'address' => 'Jl. Raya Soreang, Kab. Bandung',
                'npwp' => '02.345.678.9-012.000', 'is_active' => true,
            ],
            [
                'code' => 'CLT-0003', 'name' => 'Bapak Ahmad Fauzi', 'type' => 'INDIVIDU',
                'contact_person' => 'Ahmad Fauzi', 'phone' => '081355566677',
                'email' => 'ahmad.fauzi@gmail.com', 'address' => 'Perum Griya Asri Blok C2, Sleman',
                'npwp' => null, 'is_active' => true,
            ],
        ];

        foreach ($clients as $c) {
            Client::updateOrCreate(['code' => $c['code']], $c);
        }
    }
}
