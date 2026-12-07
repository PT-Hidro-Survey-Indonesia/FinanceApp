<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * INTI SISTEM: catatan uang masuk & keluar (buku kas).
 * type = IN  -> Pemasukan
 * type = OUT -> Pengeluaran
 * Saldo = SUM(amount WHERE IN) - SUM(amount WHERE OUT).
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('transactions', function (Blueprint $table) {
            $table->id();
            $table->string('number')->unique();           // IN-2026-0001 / OUT-2026-0001
            $table->enum('type', ['IN', 'OUT']);
            $table->date('date');
            $table->decimal('amount', 18, 2);
            $table->foreignId('category_id')->constrained('categories')->restrictOnDelete();
            $table->foreignId('client_id')->nullable()->constrained('clients')->nullOnDelete();
            $table->foreignId('project_id')->nullable()->constrained('projects')->nullOnDelete();
            $table->enum('payment_method', ['TRANSFER', 'TUNAI', 'QRIS', 'LAINNYA'])->default('TRANSFER');
            $table->string('receipt_number')->nullable();  // no. bukti/kwitansi
            $table->string('description');
            $table->text('notes')->nullable();
            $table->foreignId('created_by')->nullable()->constrained('users')->nullOnDelete();
            $table->timestamps();

            $table->index(['type', 'date']);
            $table->index('date');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('transactions');
    }
};
