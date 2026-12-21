<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use Dedoc\Scramble\Attributes\BodyParameter;
use Dedoc\Scramble\Attributes\Group;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Hash;
use Illuminate\Validation\ValidationException;
use App\Models\User;

#[Group(name: 'Autentikasi', description: 'Mulai dari sini. Kirim email & password akun terdaftar untuk mendapatkan **token**, lalu pakai token itu di header `Authorization: Bearer <token>` pada semua endpoint lain. Akun demo: `admin@hidrosurvey.id` / `hidrosurvey2026`.', weight: 1)]
class AuthController extends Controller
{
    /**
     * Login
     *
     * Masukkan email & password akun terdaftar untuk mendapatkan token akses.
     */
    #[BodyParameter('email', description: 'Email akun terdaftar', example: 'admin@hidrosurvey.id')]
    #[BodyParameter('password', description: 'Password akun', example: 'hidrosurvey2026')]
    public function login(Request $request): JsonResponse
    {
        $credentials = $request->validate([
            'email'    => ['required', 'email'],
            'password' => ['required', 'string'],
        ]);

        $user = User::where('email', $credentials['email'])->first();

        if (! $user || ! Hash::check($credentials['password'], $user->password)) {
            throw ValidationException::withMessages([
                'email' => ['Email atau password salah.'],
            ]);
        }

        $token = $user->createToken('api-token')->plainTextToken;

        return response()->json([
            'message' => 'Login berhasil.',
            'data'    => [
                'user'  => ['id' => $user->id, 'name' => $user->name, 'email' => $user->email, 'role' => $user->role],
                'token' => $token,
            ],
        ]);
    }

    /** Data user yang sedang login. */
    public function me(Request $request): JsonResponse
    {
        $u = $request->user();

        return response()->json([
            'data' => ['id' => $u->id, 'name' => $u->name, 'email' => $u->email, 'role' => $u->role],
        ]);
    }

    /** Logout -> hapus token yang sedang dipakai. */
    public function logout(Request $request): JsonResponse
    {
        $request->user()->currentAccessToken()->delete();

        return response()->json(['message' => 'Logout berhasil.']);
    }
}
