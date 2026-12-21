<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use Dedoc\Scramble\Attributes\BodyParameter;
use Dedoc\Scramble\Attributes\Group;
use Dedoc\Scramble\Attributes\Response;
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
    #[Response(200, description: 'Login berhasil', examples: [[
        'message' => 'Login berhasil.',
        'data' => [
            'user' => ['id' => 1, 'name' => 'Administrator', 'email' => 'admin@hidrosurvey.id', 'role' => 'ADMIN'],
            'token' => '1|aBcDeF0123456789GhIjKlMnOpQrStUvWxYz',
        ],
    ]])]
    #[Response(422, description: 'Email atau password salah', examples: [[
        'message' => 'Email atau password salah.',
        'errors' => ['email' => ['Email atau password salah.']],
    ]])]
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

    /**
     * Profil user login
     *
     * Kembalikan data user yang sedang memakai token ini.
     */
    #[Response(200, description: 'Data user', examples: [[
        'data' => ['id' => 1, 'name' => 'Administrator', 'email' => 'admin@hidrosurvey.id', 'role' => 'ADMIN'],
    ]])]
    public function me(Request $request): JsonResponse
    {
        $u = $request->user();

        return response()->json([
            'data' => ['id' => $u->id, 'name' => $u->name, 'email' => $u->email, 'role' => $u->role],
        ]);
    }

    /**
     * Logout
     *
     * Hapus token yang sedang dipakai sehingga tidak bisa dipakai lagi.
     */
    #[Response(200, description: 'Logout berhasil', examples: [[
        'message' => 'Logout berhasil.',
    ]])]
    public function logout(Request $request): JsonResponse
    {
        $request->user()->currentAccessToken()->delete();

        return response()->json(['message' => 'Logout berhasil.']);
    }
}
