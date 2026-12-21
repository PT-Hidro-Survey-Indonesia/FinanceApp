<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\ClientRequest;
use App\Http\Resources\ClientResource;
use App\Models\Client;
use Dedoc\Scramble\Attributes\BodyParameter;
use Dedoc\Scramble\Attributes\Response;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

#[\Dedoc\Scramble\Attributes\Group(name: 'Klien', description: 'Master data klien. Kode dibuat otomatis (`CLT-0001`).', weight: 5)]
class ClientController extends Controller
{
    /**
     * Daftar klien
     *
     * Filter opsional: `search`, `type`, `active` (1|0), `per_page`.
     */
    #[Response(200, description: 'Daftar klien (paginasi)', examples: [[
        'data' => [[
            'id' => 1, 'code' => 'CLT-0001', 'name' => 'PT Air Jernih Nusantara', 'type' => 'KORPORAT',
            'contact_person' => 'Budi Santoso', 'phone' => '081234567890', 'email' => 'procurement@airjernih.co.id',
            'address' => 'Jl. Sudirman No. 10, Jakarta Pusat', 'npwp' => '01.234.567.8-901.000',
            'is_active' => true, 'notes' => null, 'projects_count' => 2,
        ]],
        'links' => ['first' => 'http://127.0.0.1:8000/api/clients?page=1', 'last' => 'http://127.0.0.1:8000/api/clients?page=1', 'prev' => null, 'next' => null],
        'meta' => ['current_page' => 1, 'from' => 1, 'last_page' => 1, 'per_page' => 25, 'to' => 1, 'total' => 1],
    ]])]
    public function index(Request $request)
    {
        $query = Client::query()->withCount('projects');

        if ($request->filled('search')) {
            $s = $request->string('search');
            $query->where(fn ($q) => $q->where('name', 'like', "%{$s}%")
                ->orWhere('code', 'like', "%{$s}%"));
        }
        if ($request->filled('type')) {
            $query->where('type', $request->string('type'));
        }
        if ($request->filled('active')) {
            $query->where('is_active', $request->boolean('active'));
        }

        return ClientResource::collection($query->orderBy('name')->paginate($request->integer('per_page', 25)));
    }

    /**
     * Tambah klien
     *
     * Buat klien baru. Hanya `name` yang wajib; `code` dibuat otomatis
     * (mis. `CLT-0001`) kalau dikosongkan. `type` = INDIVIDU, KORPORAT, atau PEMERINTAH.
     */
    #[BodyParameter('name', 'Nama klien / perusahaan', example: 'PT Air Jernih Nusantara')]
    #[BodyParameter('type', 'INDIVIDU | KORPORAT | PEMERINTAH', example: 'KORPORAT')]
    #[BodyParameter('code', 'Kode klien (opsional, otomatis bila kosong)', example: 'CLT-0001')]
    #[BodyParameter('contact_person', 'Nama PIC (opsional)', example: 'Budi Santoso')]
    #[BodyParameter('phone', 'Nomor telepon (opsional)', example: '081234567890')]
    #[BodyParameter('email', 'Email (opsional)', example: 'procurement@airjernih.co.id')]
    #[BodyParameter('address', 'Alamat (opsional)', example: 'Jl. Sudirman No. 10, Jakarta Pusat')]
    #[BodyParameter('npwp', 'NPWP (opsional)', example: '01.234.567.8-901.000')]
    public function store(ClientRequest $request): JsonResponse
    {
        $data = $request->validated();
        $data['code'] = $data['code'] ?? $this->generateCode();

        $client = Client::create($data)->refresh();

        return (new ClientResource($client))
            ->additional(['message' => 'Klien berhasil dibuat.'])
            ->response()
            ->setStatusCode(201);
    }

    public function show(Client $client): ClientResource
    {
        return new ClientResource($client->loadCount('projects'));
    }

    public function update(ClientRequest $request, Client $client): ClientResource
    {
        $client->update($request->validated());

        return new ClientResource($client);
    }

    public function destroy(Client $client): JsonResponse
    {
        if ($client->transactions()->exists() || $client->projects()->exists()) {
            return response()->json([
                'message' => 'Klien tidak bisa dihapus karena masih terkait proyek/transaksi. Nonaktifkan saja.',
            ], 422);
        }

        $client->delete();

        return response()->json(['message' => 'Klien berhasil dihapus.']);
    }

    /** Buat kode otomatis: CLT-0001 */
    private function generateCode(): string
    {
        $last = Client::orderByRaw('CAST(SUBSTR(code, -4) AS INTEGER) DESC')
            ->where('code', 'like', 'CLT-%')->value('code');
        $next = ($last && preg_match('/(\d+)$/', $last, $m)) ? (int) $m[1] + 1 : 1;

        return sprintf('CLT-%04d', $next);
    }
}
