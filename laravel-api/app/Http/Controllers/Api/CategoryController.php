<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\CategoryRequest;
use App\Http\Resources\CategoryResource;
use App\Models\Category;
use Dedoc\Scramble\Attributes\BodyParameter;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

#[\Dedoc\Scramble\Attributes\Group(name: 'Kategori', description: 'Master kategori pemasukan (IN) / pengeluaran (OUT). Tiap kategori punya `code` unik, mis. `EXP-SEWA-ALAT`.', weight: 4)]
class CategoryController extends Controller
{
    /** GET /api/categories?type=IN|OUT&active=1&search=... */
    public function index(Request $request)
    {
        $query = Category::query();

        if ($request->filled('type')) {
            $query->where('type', $request->string('type'));
        }
        if ($request->filled('active')) {
            $query->where('is_active', $request->boolean('active'));
        }
        if ($request->filled('search')) {
            $query->where('name', 'like', '%' . $request->string('search') . '%');
        }

        return CategoryResource::collection($query->orderBy('type')->orderBy('name')->get());
    }

    /**
     * Tambah kategori
     *
     * Buat kategori baru. `type` wajib IN (pemasukan) atau OUT (pengeluaran).
     * `code` opsional tapi disarankan sebagai penanda unik, mis. `EXP-SEWA-ALAT`.
     */
    #[BodyParameter('name', 'Nama kategori', example: 'Sewa Alat Survei')]
    #[BodyParameter('type', 'IN = pemasukan, OUT = pengeluaran', example: 'OUT')]
    #[BodyParameter('code', 'Kode unik kategori (opsional)', example: 'EXP-SEWA-ALAT')]
    #[BodyParameter('description', 'Keterangan (opsional)', example: 'Sewa GPS geodetik, drone, dan alat ukur')]
    #[BodyParameter('is_active', 'Status aktif (default true)', example: true)]
    public function store(CategoryRequest $request): JsonResponse
    {
        $category = Category::create($request->validated())->refresh();

        return (new CategoryResource($category))
            ->additional(['message' => 'Kategori berhasil dibuat.'])
            ->response()
            ->setStatusCode(201);
    }

    public function show(Category $category): CategoryResource
    {
        return new CategoryResource($category);
    }

    public function update(CategoryRequest $request, Category $category): CategoryResource
    {
        $category->update($request->validated());

        return new CategoryResource($category);
    }

    public function destroy(Category $category): JsonResponse
    {
        if ($category->transactions()->exists()) {
            return response()->json([
                'message' => 'Kategori tidak bisa dihapus karena masih dipakai transaksi. Nonaktifkan saja.',
            ], 422);
        }

        $category->delete();

        return response()->json(['message' => 'Kategori berhasil dihapus.']);
    }
}
