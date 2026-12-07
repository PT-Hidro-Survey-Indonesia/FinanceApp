<?php

use App\Http\Controllers\Api\AuthController;
use App\Http\Controllers\Api\CategoryController;
use App\Http\Controllers\Api\ClientController;
use App\Http\Controllers\Api\ProjectController;
use App\Http\Controllers\Api\ReportController;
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

    // Laporan
    Route::prefix('reports')->group(function () {
        Route::get('/summary', [ReportController::class, 'summary']);
        Route::get('/by-category', [ReportController::class, 'byCategory']);
        Route::get('/by-project', [ReportController::class, 'byProject']);
        Route::get('/monthly', [ReportController::class, 'monthly']);
    });
});
