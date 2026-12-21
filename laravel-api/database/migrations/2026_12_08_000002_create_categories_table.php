<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Kategori pemasukan/pengeluaran.
 * type = IN  -> kategori Pemasukan
 * type = OUT -> kategori Pengeluaran
 * Menggantikan Chart of Accounts yang kompleks dengan daftar kategori sederhana.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('categories', function (Blueprint $table) {
            $table->id();
            $table->string('code')->nullable()->unique();   // kode unik jenis kategori, mis. EXP-SEWA-ALAT
            $table->string('name');
            $table->enum('type', ['IN', 'OUT']);
            $table->string('description')->nullable();
            $table->boolean('is_active')->default(true);
            $table->timestamps();

            $table->unique(['name', 'type']);
            $table->index('type');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('categories');
    }
};
