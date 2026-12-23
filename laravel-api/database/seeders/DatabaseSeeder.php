<?php

namespace Database\Seeders;

use App\Models\User;
use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\Hash;

class DatabaseSeeder extends Seeder
{
    public function run(): void
    {
        // User admin default
        User::firstOrCreate(
            ['email' => 'admin@hidrosurvey.id'],
            [
                'name'     => 'Administrator',
                'role'     => 'ADMIN',
                'password' => Hash::make('hidrosurvey2026'),
            ]
        );

        // Kategori default (Pemasukan & Pengeluaran)
        $this->call(CategorySeeder::class);

        // Data contoh (dummy) agar portal /docs bisa langsung dicoba.
        // ProjectSeeder butuh klien, jadi dijalankan setelah ClientSeeder.
        $this->call(ClientSeeder::class);
        $this->call(ProjectSeeder::class);
    }
}
