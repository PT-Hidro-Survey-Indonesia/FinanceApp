<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\TransactionRequest;
use App\Http\Resources\TransactionResource;
use App\Models\Transaction;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class TransactionController extends Controller
{
    /**
     * GET /api/transactions
     * Filter: type=IN|OUT, category_id, client_id, project_id,
     *         date_from, date_to, search, per_page
     */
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
