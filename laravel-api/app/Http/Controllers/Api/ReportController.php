<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Models\Transaction;
use Dedoc\Scramble\Attributes\QueryParameter;
use Dedoc\Scramble\Attributes\Response;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

#[\Dedoc\Scramble\Attributes\Group(name: 'Laporan', description: 'Rekap kas dari data transaksi: ringkasan periode, per kategori, per proyek, dan arus kas bulanan. Semua menerima filter `date_from` & `date_to`.', weight: 7)]
class ReportController extends Controller
{
    /**
     * GET /api/reports/summary?date_from&date_to
     * Ringkasan: total pemasukan, total pengeluaran, selisih (laba/rugi kas),
     * dan saldo kas berjalan s/d date_to.
     */
    #[QueryParameter('date_from', 'Tanggal awal periode (opsional)', required: false, example: '2026-12-01')]
    #[QueryParameter('date_to', 'Tanggal akhir periode (opsional)', required: false, example: '2026-12-31')]
    #[Response(200, description: 'Ringkasan kas periode', examples: [[
        'data' => [
            'period' => ['from' => '2026-12-01', 'to' => '2026-12-31'],
            'total_pemasukan' => 30000000, 'total_pengeluaran' => 12500000,
            'selisih' => 17500000, 'saldo_berjalan' => 17500000, 'jumlah_transaksi' => 5,
        ],
    ]])]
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
    #[QueryParameter('type', 'Saring per jenis: IN atau OUT (opsional)', required: false, example: 'OUT')]
    #[QueryParameter('date_from', 'Tanggal awal periode (opsional)', required: false, example: '2026-12-01')]
    #[QueryParameter('date_to', 'Tanggal akhir periode (opsional)', required: false, example: '2026-12-31')]
    #[Response(200, description: 'Rekap per kategori', examples: [[
        'data' => [
            'period' => ['from' => '2026-12-01', 'to' => '2026-12-31'],
            'pemasukan' => [
                ['category_id' => 1, 'name' => 'Jasa Survei', 'type' => 'IN', 'type_label' => 'Pemasukan', 'total' => 30000000, 'count' => 1],
            ],
            'pengeluaran' => [
                ['category_id' => 8, 'name' => 'Sewa Alat Survei', 'type' => 'OUT', 'type_label' => 'Pengeluaran', 'total' => 7500000, 'count' => 2],
                ['category_id' => 10, 'name' => 'Transportasi', 'type' => 'OUT', 'type_label' => 'Pengeluaran', 'total' => 5000000, 'count' => 3],
            ],
        ],
    ]])]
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
    #[QueryParameter('date_from', 'Tanggal awal periode (opsional)', required: false, example: '2026-12-01')]
    #[QueryParameter('date_to', 'Tanggal akhir periode (opsional)', required: false, example: '2026-12-31')]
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
    #[QueryParameter('year', 'Tahun yang direkap (default: tahun berjalan)', required: false, example: 2026)]
    #[Response(200, description: 'Arus kas per bulan', examples: [[
        'data' => [
            'year' => 2026,
            'months' => [
                ['month' => 1, 'pemasukan' => 0, 'pengeluaran' => 0, 'selisih' => 0],
                ['month' => 12, 'pemasukan' => 30000000, 'pengeluaran' => 12500000, 'selisih' => 17500000],
            ],
        ],
    ]])]
    public function monthly(Request $request): JsonResponse
    {
        $year = $request->integer('year', now()->year);

        // Agregasi di PHP agar portabel lintas driver (tanpa strftime/extract).
        // Data satu tahun kecil, jadi aman diproses di aplikasi.
        $rows = Transaction::query()
            ->whereYear('date', $year)
            ->get(['type', 'date', 'amount']);

        $months = [];
        for ($m = 1; $m <= 12; $m++) {
            $months[$m] = ['month' => $m, 'pemasukan' => 0.0, 'pengeluaran' => 0.0, 'selisih' => 0.0];
        }

        foreach ($rows as $t) {
            $m = $t->date->month;
            if ($t->type === 'IN') {
                $months[$m]['pemasukan'] += (float) $t->amount;
            } else {
                $months[$m]['pengeluaran'] += (float) $t->amount;
            }
        }

        foreach ($months as &$row) {
            $row['selisih'] = $row['pemasukan'] - $row['pengeluaran'];
        }
        unset($row);

        return response()->json(['data' => ['year' => $year, 'months' => array_values($months)]]);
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
