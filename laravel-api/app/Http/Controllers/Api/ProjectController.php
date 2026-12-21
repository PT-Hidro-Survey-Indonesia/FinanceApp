<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\ProjectRequest;
use App\Http\Resources\ProjectResource;
use App\Models\Project;
use Dedoc\Scramble\Attributes\BodyParameter;
use Dedoc\Scramble\Attributes\Response;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

#[\Dedoc\Scramble\Attributes\Group(name: 'Proyek', description: 'Master data proyek (opsional punya klien). Kode dibuat otomatis (`PRJ-2026-0001`).', weight: 6)]
class ProjectController extends Controller
{
    /**
     * Daftar proyek
     *
     * Filter opsional: `search`, `status`, `client_id`, `per_page`.
     */
    #[Response(200, description: 'Daftar proyek (paginasi)', examples: [[
        'data' => [[
            'id' => 1, 'code' => 'PRJ-2026-0001', 'name' => 'Survei Geolistrik Air Tanah - Kab. Bandung',
            'client_id' => 1, 'client' => ['id' => 1, 'code' => 'CLT-0001', 'name' => 'PT Air Jernih Nusantara'],
            'status' => 'AKTIF', 'start_date' => '2026-12-01', 'end_date' => '2027-02-28',
            'location' => 'Soreang, Kab. Bandung, Jawa Barat', 'contract_value' => 150000000, 'description' => null,
        ]],
        'links' => ['first' => 'http://127.0.0.1:8000/api/projects?page=1', 'last' => 'http://127.0.0.1:8000/api/projects?page=1', 'prev' => null, 'next' => null],
        'meta' => ['current_page' => 1, 'from' => 1, 'last_page' => 1, 'per_page' => 25, 'to' => 1, 'total' => 1],
    ]])]
    public function index(Request $request)
    {
        $query = Project::query()->with('client');

        if ($request->filled('search')) {
            $s = $request->string('search');
            $query->where(fn ($q) => $q->where('name', 'like', "%{$s}%")
                ->orWhere('code', 'like', "%{$s}%"));
        }
        if ($request->filled('status')) {
            $query->where('status', $request->string('status'));
        }
        if ($request->filled('client_id')) {
            $query->where('client_id', $request->integer('client_id'));
        }

        return ProjectResource::collection($query->latest()->paginate($request->integer('per_page', 25)));
    }

    /**
     * Tambah proyek
     *
     * Buat proyek baru. Hanya `name` yang wajib; `code` dibuat otomatis
     * (mis. `PRJ-2026-0001`) kalau dikosongkan. `client_id` mengacu ke klien
     * yang ada. `status` = AKTIF, SELESAI, atau BATAL.
     */
    #[BodyParameter('name', 'Nama proyek', example: 'Survei Geolistrik Air Tanah - Kab. Bandung')]
    #[BodyParameter('client_id', 'ID klien pemilik proyek (opsional)', example: 1)]
    #[BodyParameter('code', 'Kode proyek (opsional, otomatis bila kosong)', example: 'PRJ-2026-0001')]
    #[BodyParameter('status', 'AKTIF | SELESAI | BATAL', example: 'AKTIF')]
    #[BodyParameter('start_date', 'Tanggal mulai (opsional)', example: '2026-12-01')]
    #[BodyParameter('end_date', 'Tanggal selesai (opsional)', example: '2027-02-28')]
    #[BodyParameter('location', 'Lokasi proyek (opsional)', example: 'Soreang, Kab. Bandung, Jawa Barat')]
    #[BodyParameter('contract_value', 'Nilai kontrak dalam Rupiah (opsional)', example: 150000000)]
    public function store(ProjectRequest $request): JsonResponse
    {
        $data = $request->validated();
        $data['code'] = $data['code'] ?? $this->generateCode();

        $project = Project::create($data)->refresh();

        return (new ProjectResource($project->load('client')))
            ->additional(['message' => 'Proyek berhasil dibuat.'])
            ->response()
            ->setStatusCode(201);
    }

    public function show(Project $project): ProjectResource
    {
        return new ProjectResource($project->load('client'));
    }

    public function update(ProjectRequest $request, Project $project): ProjectResource
    {
        $project->update($request->validated());

        return new ProjectResource($project->load('client'));
    }

    public function destroy(Project $project): JsonResponse
    {
        if ($project->transactions()->exists()) {
            return response()->json([
                'message' => 'Proyek tidak bisa dihapus karena masih dipakai transaksi.',
            ], 422);
        }

        $project->delete();

        return response()->json(['message' => 'Proyek berhasil dihapus.']);
    }

    /** Buat kode otomatis: PRJ-2026-0001 */
    private function generateCode(): string
    {
        $year = now()->year;
        $last = Project::where('code', 'like', "PRJ-{$year}-%")
            ->orderByRaw('CAST(SUBSTR(code, -4) AS INTEGER) DESC')->value('code');
        $next = ($last && preg_match('/(\d+)$/', $last, $m)) ? (int) $m[1] + 1 : 1;

        return sprintf('PRJ-%d-%04d', $year, $next);
    }
}
