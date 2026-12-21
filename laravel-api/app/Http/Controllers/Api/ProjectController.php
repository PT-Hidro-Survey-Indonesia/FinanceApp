<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\ProjectRequest;
use App\Http\Resources\ProjectResource;
use App\Models\Project;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

#[\Dedoc\Scramble\Attributes\Group(name: 'Proyek', description: 'Master data proyek (opsional punya klien). Kode dibuat otomatis (`PRJ-2026-0001`).', weight: 6)]
class ProjectController extends Controller
{
    /** GET /api/projects?search=...&status=...&client_id=... */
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
