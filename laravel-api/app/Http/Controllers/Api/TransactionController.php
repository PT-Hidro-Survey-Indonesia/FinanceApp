<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\TransactionRequest;
use App\Http\Resources\TransactionResource;
use App\Models\Transaction;
use Dedoc\Scramble\Attributes\BodyParameter;
use Dedoc\Scramble\Attributes\Group;
use Dedoc\Scramble\Attributes\Response;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

#[Group(name: 'Transaksi', description: 'Inti buku kas: catatan uang masuk (IN) & keluar (OUT). Nomor dibuat otomatis (`IN-2026-0001` / `OUT-2026-0001`). Kategori harus sesuai tipe transaksi (IN pakai kategori IN, OUT pakai kategori OUT).', weight: 2)]
class TransactionController extends Controller
{
    /**
     * Daftar transaksi
     *
     * Mendukung filter: `type` (IN|OUT), `category_id`, `client_id`, `project_id`,
     * `date_from`, `date_to`, `search`, dan `per_page`.
     */
    #[Response(200, description: 'Daftar transaksi (paginasi)', examples: [[
        'data' => [[
            'id' => 3, 'number' => 'IN-2026-0001', 'type' => 'IN', 'type_label' => 'Pemasukan',
            'date' => '2026-12-01', 'amount' => 30000000, 'category_id' => 1,
            'category' => ['id' => 1, 'code' => 'INC-JASA-SURVEI', 'name' => 'Jasa Survei', 'type' => 'IN'],
            'client_id' => 1, 'project_id' => 1, 'payment_method' => 'TRANSFER', 'receipt_number' => null,
            'description' => 'DP proyek survei PT Air Jernih', 'notes' => null,
            'attachments_count' => 0, 'created_at' => '2026-12-01T08:00:00.000000Z', 'updated_at' => '2026-12-01T08:00:00.000000Z',
        ]],
        'links' => ['first' => 'http://127.0.0.1:8000/api/transactions?page=1', 'last' => 'http://127.0.0.1:8000/api/transactions?page=1', 'prev' => null, 'next' => null],
        'meta' => ['current_page' => 1, 'from' => 1, 'last_page' => 1, 'per_page' => 25, 'to' => 1, 'total' => 1],
    ]])]
    public function index(Request $request)
    {
        $query = Transaction::query()->with(['category', 'client', 'project'])->withCount('attachments');

        if ($request->filled('type')) {
            $query->where('type', $request->string('type'));
        }
        if ($request->filled('category_id')) {
            $query->where('category_id', $request->integer('category_id'));
        }
        if ($request->filled('client_id')) {
            $query->where('client_id', $request->integer('client_id'));
        }
        if ($request->filled('project_id')) {
            $query->where('project_id', $request->integer('project_id'));
        }
        if ($request->filled('date_from')) {
            $query->whereDate('date', '>=', $request->date('date_from'));
        }
        if ($request->filled('date_to')) {
            $query->whereDate('date', '<=', $request->date('date_to'));
        }
        if ($request->filled('search')) {
            $s = $request->string('search');
            $query->where(fn ($q) => $q->where('description', 'like', "%{$s}%")
                ->orWhere('number', 'like', "%{$s}%")
                ->orWhere('receipt_number', 'like', "%{$s}%"));
        }

        $transactions = $query->orderBy('date', 'desc')->orderBy('id', 'desc')
            ->paginate($request->integer('per_page', 25));

        return TransactionResource::collection($transactions);
    }

    /**
     * Catat transaksi
     *
     * Simpan transaksi baru (pemasukan/pengeluaran). Nomor dibuat otomatis.
     */
    #[BodyParameter('type', description: 'IN = pemasukan, OUT = pengeluaran', example: 'IN')]
    #[BodyParameter('date', description: 'Tanggal transaksi (YYYY-MM-DD)', example: '2026-12-01')]
    #[BodyParameter('amount', description: 'Nominal dalam Rupiah', example: 30000000)]
    #[BodyParameter('category_id', description: 'ID kategori (harus sesuai tipe)', example: 1)]
    #[BodyParameter('payment_method', description: 'TRANSFER | TUNAI | QRIS | LAINNYA', example: 'TRANSFER')]
    #[BodyParameter('description', description: 'Keterangan transaksi', example: 'DP proyek survei PT Air Jernih')]
    #[BodyParameter('client_id', description: 'ID klien (opsional)', example: 1)]
    #[BodyParameter('project_id', description: 'ID proyek (opsional)', example: 1)]
    #[Response(201, description: 'Transaksi berhasil dicatat', examples: [[
        'data' => [
            'id' => 4, 'number' => 'IN-2026-0002', 'type' => 'IN', 'type_label' => 'Pemasukan',
            'date' => '2026-12-01', 'amount' => 30000000, 'category_id' => 1, 'client_id' => 1, 'project_id' => 1,
            'payment_method' => 'TRANSFER', 'description' => 'DP proyek survei PT Air Jernih',
            'created_at' => '2026-12-01T08:05:00.000000Z', 'updated_at' => '2026-12-01T08:05:00.000000Z',
        ],
        'message' => 'Transaksi berhasil dicatat.',
    ]])]
    #[Response(422, description: 'Validasi gagal', examples: [[
        'message' => 'Kategori harus bertipe sama dengan transaksi (IN/OUT).',
        'errors' => ['category_id' => ['Kategori harus bertipe sama dengan transaksi (IN/OUT).']],
    ]])]
    public function store(TransactionRequest $request): JsonResponse
    {
        $data = $request->validated();
        $data['number']     = Transaction::generateNumber($data['type']);
        $data['created_by'] = $request->user()?->id;

        $transaction = Transaction::create($data)->refresh();

        return (new TransactionResource($transaction->load(['category', 'client', 'project'])))
            ->additional(['message' => 'Transaksi berhasil dicatat.'])
            ->response()
            ->setStatusCode(201);
    }

    public function show(Transaction $transaction): TransactionResource
    {
        return new TransactionResource(
            $transaction->load(['category', 'client', 'project', 'creator', 'attachments'])
        );
    }

    public function update(TransactionRequest $request, Transaction $transaction): TransactionResource
    {
        // Nomor & tipe prefix tidak diubah agar jejak dokumen konsisten.
        $transaction->update($request->validated());

        return new TransactionResource($transaction->load(['category', 'client', 'project']));
    }

    public function destroy(Transaction $transaction): JsonResponse
    {
        // Hapus lampiran lewat model agar file fisik ikut terhapus
        // (cascade DB hanya menghapus baris, bukan file).
        $transaction->attachments->each->delete();
        $transaction->delete();

        return response()->json(['message' => 'Transaksi berhasil dihapus.']);
    }
}
