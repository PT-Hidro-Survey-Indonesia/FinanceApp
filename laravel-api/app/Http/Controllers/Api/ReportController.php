<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Models\Transaction;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

class ReportController extends Controller
{
    /**
     * GET /api/reports/summary?date_from&date_to
     * Ringkasan: total pemasukan, total pengeluaran, selisih (laba/rugi kas),
     * dan saldo kas berjalan s/d date_to.
     */
    public function summary(Request $request): JsonResponse
    {
        [$from, $to] = $this->range($request);

        $base = Transaction::query();
        if ($from) $base->whereDate('date', '>=', $from);
        if ($to)   $base->whereDate('date', '<=', $to);

        $totalIn  = (clone $base)->income()->sum('amount');
        $totalOut = (clone $base)->expense()->sum('amount');

        // Saldo kas berjalan: seluruh IN - OUT s/d tanggal akhir periode.
        $runningQuery = Transaction::query();
        if ($to) $runningQuery->whereDate('date', '<=', $to);
        $saldoBerjalan = (clone $runningQuery)->income()->sum('amount')
            - (clone $runningQuery)->expense()->sum('amount');

        return response()->json([
            'data' => [
                'period'           => ['from' => $from, 'to' => $to],
                'total_pemasukan'  => (float) $totalIn,
                'total_pengeluaran' => (float) $totalOut,
                'selisih'          => (float) ($totalIn - $totalOut),
                'saldo_berjalan'   => (float) $saldoBerjalan,
                'jumlah_transaksi' => (clone $base)->count(),
            ],
        ]);
    }

    /**
     * GET /api/reports/by-category?type=IN|OUT&date_from&date_to
     * Laba rugi sederhana: total per kategori.
     */
    public function byCategory(Request $request): JsonResponse
    {
        [$from, $to] = $this->range($request);

        $rows = Transaction::query()
            ->select('categories.id', 'categories.name', 'categories.type',
                DB::raw('SUM(transactions.amount) as total'),
                DB::raw('COUNT(transactions.id) as count'))
            ->join('categories', 'categories.id', '=', 'transactions.category_id')
            ->when($request->filled('type'), fn ($q) => $q->where('transactions.type', $request->string('type')))
            ->when($from, fn ($q) => $q->whereDate('transactions.date', '>=', $from))
            ->when($to, fn ($q) => $q->whereDate('transactions.date', '<=', $to))
            ->groupBy('categories.id', 'categories.name', 'categories.type')
            ->orderByDesc('total')
            ->get()
            ->map(fn ($r) => [
                'category_id' => $r->id,
                'name'        => $r->name,
                'type'        => $r->type,
                'type_label'  => $r->type === 'IN' ? 'Pemasukan' : 'Pengeluaran',
                'total'       => (float) $r->total,
                'count'       => (int) $r->count,
            ]);

        return response()->json([
            'data' => [
                'period'     => ['from' => $from, 'to' => $to],
                'pemasukan'  => $rows->where('type', 'IN')->values(),
                'pengeluaran' => $rows->where('type', 'OUT')->values(),
            ],
        ]);
    }

    /**
     * GET /api/reports/by-project?date_from&date_to
     * Rekap pemasukan/pengeluaran per proyek.
     */
    public function byProject(Request $request): JsonResponse
    {
        [$from, $to] = $this->range($request);

        $rows = Transaction::query()
            ->select('projects.id', 'projects.code', 'projects.name',
                DB::raw("SUM(CASE WHEN transactions.type='IN'  THEN transactions.amount ELSE 0 END) as total_in"),
                DB::raw("SUM(CASE WHEN transactions.type='OUT' THEN transactions.amount ELSE 0 END) as total_out"))
            ->join('projects', 'projects.id', '=', 'transactions.project_id')
            ->when($from, fn ($q) => $q->whereDate('transactions.date', '>=', $from))
            ->when($to, fn ($q) => $q->whereDate('transactions.date', '<=', $to))
            ->groupBy('projects.id', 'projects.code', 'projects.name')
            ->get()
            ->map(fn ($r) => [
                'project_id' => $r->id,
                'code'       => $r->code,
                'name'       => $r->name,
                'pemasukan'  => (float) $r->total_in,
                'pengeluaran' => (float) $r->total_out,
                'selisih'    => (float) ($r->total_in - $r->total_out),
            ]);

        return response()->json([
            'data' => ['period' => ['from' => $from, 'to' => $to], 'projects' => $rows],
        ]);
    }

    /**
     * GET /api/reports/monthly?year=2026
     * Arus kas per bulan dalam satu tahun.
     */
    public function monthly(Request $request): JsonResponse
    {
        $year = $request->integer('year', now()->year);

        $rows = Transaction::query()
            ->selectRaw("CAST(strftime('%m', date) AS INTEGER) as month")
            ->selectRaw("SUM(CASE WHEN type='IN'  THEN amount ELSE 0 END) as total_in")
            ->selectRaw("SUM(CASE WHEN type='OUT' THEN amount ELSE 0 END) as total_out")
            ->whereRaw("strftime('%Y', date) = ?", [(string) $year])
            ->groupByRaw("strftime('%m', date)")
            ->get()
            ->keyBy('month');

        $months = [];
        for ($m = 1; $m <= 12; $m++) {
            $in  = (float) ($rows[$m]->total_in ?? 0);
            $out = (float) ($rows[$m]->total_out ?? 0);
            $months[] = [
                'month'       => $m,
                'pemasukan'   => $in,
                'pengeluaran' => $out,
                'selisih'     => $in - $out,
            ];
        }

        return response()->json(['data' => ['year' => $year, 'months' => $months]]);
    }

    /** Ambil rentang tanggal dari request (opsional). */
    private function range(Request $request): array
    {
        return [
            $request->filled('date_from') ? $request->date('date_from')->toDateString() : null,
            $request->filled('date_to') ? $request->date('date_to')->toDateString() : null,
        ];
    }
}
