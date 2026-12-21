<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\AttachmentRequest;
use App\Http\Resources\TransactionAttachmentResource;
use App\Models\Transaction;
use App\Models\TransactionAttachment;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\StreamedResponse;

#[\Dedoc\Scramble\Attributes\Group(name: 'Bukti Dokumen', description: 'Lampiran nota/kwitansi per transaksi (JPG/PNG/WEBP/PDF, maks 5 MB). Disimpan di storage privat, diunduh lewat token.', weight: 3)]
class TransactionAttachmentController extends Controller
{
    /** GET /api/transactions/{transaction}/attachments */
    public function index(Transaction $transaction)
    {
        return TransactionAttachmentResource::collection(
            $transaction->attachments()->latest()->get()
        );
    }

    /** POST /api/transactions/{transaction}/attachments (multipart, field: file) */
    public function store(AttachmentRequest $request, Transaction $transaction): JsonResponse
    {
        $file = $request->file('file');
        $path = $file->store("attachments/{$transaction->id}", 'local');

        $attachment = $transaction->attachments()->create([
            'disk'          => 'local',
            'path'          => $path,
            'original_name' => $file->getClientOriginalName(),
            'mime_type'     => $file->getClientMimeType(),
            'size'          => $file->getSize(),
            'uploaded_by'   => $request->user()?->id,
        ]);

        return (new TransactionAttachmentResource($attachment))
            ->additional(['message' => 'Bukti dokumen berhasil diunggah.'])
            ->response()
            ->setStatusCode(201);
    }

    /** GET /api/transactions/{transaction}/attachments/{attachment}/download */
    public function download(Transaction $transaction, TransactionAttachment $attachment): StreamedResponse
    {
        abort_unless($attachment->transaction_id === $transaction->id, 404);

        $disk = \Illuminate\Support\Facades\Storage::disk($attachment->disk);
        abort_unless($disk->exists($attachment->path), 404, 'File tidak ditemukan.');

        return $disk->download($attachment->path, $attachment->original_name);
    }

    /** DELETE /api/transactions/{transaction}/attachments/{attachment} */
    public function destroy(Transaction $transaction, TransactionAttachment $attachment): JsonResponse
    {
        abort_unless($attachment->transaction_id === $transaction->id, 404);

        $attachment->delete(); // event 'deleting' menghapus file fisik

        return response()->json(['message' => 'Bukti dokumen berhasil dihapus.']);
    }
}
