<?php

use App\Http\Controllers\Api\AuthController;
use App\Http\Controllers\Api\CategoryController;
use App\Http\Controllers\Api\ClientController;
use App\Http\Controllers\Api\ProjectController;
use App\Http\Controllers\Api\ReportController;
use App\Http\Controllers\Api\TransactionAttachmentController;
use App\Http\Controllers\Api\TransactionController;
use Illuminate\Support\Facades\Route;

/*
|--------------------------------------------------------------------------
| API Buku Kas Hidrosurvey.id
|--------------------------------------------------------------------------
| Fokus: Pemasukan & Pengeluaran. Auth memakai Sanctum token.
*/

// ─── Publik ──────────────────────────────────────────────────────────
Route::post('/login', [AuthController::class, 'login']);

// ─── Terproteksi (butuh token) ──────────────────────────────────────
Route::middleware('auth:sanctum')->group(function () {
    Route::get('/me', [AuthController::class, 'me']);
    Route::post('/logout', [AuthController::class, 'logout']);

    // Master data
    Route::apiResource('categories', CategoryController::class);
    Route::apiResource('clients', ClientController::class);
    Route::apiResource('projects', ProjectController::class);

    // Inti: catatan uang masuk & keluar
    Route::apiResource('transactions', TransactionController::class);

    // Lampiran bukti dokumen per transaksi
    Route::scopeBindings()->group(function () {
        Route::get('transactions/{transaction}/attachments', [TransactionAttachmentController::class, 'index'])
            ->name('transactions.attachments.index');
        Route::post('transactions/{transaction}/attachments', [TransactionAttachmentController::class, 'store'])
            ->name('transactions.attachments.store');
        Route::get('transactions/{transaction}/attachments/{attachment}/download', [TransactionAttachmentController::class, 'download'])
            ->name('transactions.attachments.download');
        Route::delete('transactions/{transaction}/attachments/{attachment}', [TransactionAttachmentController::class, 'destroy'])
            ->name('transactions.attachments.destroy');
    });

    // Laporan
    Route::prefix('reports')->group(function () {
        Route::get('/summary', [ReportController::class, 'summary']);
        Route::get('/by-category', [ReportController::class, 'byCategory']);
        Route::get('/by-project', [ReportController::class, 'byProject']);
        Route::get('/monthly', [ReportController::class, 'monthly']);
    });
});
