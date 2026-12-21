<?php

namespace App\Http\Requests;

use Illuminate\Foundation\Http\FormRequest;

class AttachmentRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true;
    }

    public function rules(): array
    {
        return [
            'file' => [
                'required',
                'file',
                'mimes:jpg,jpeg,png,webp,pdf',
                'max:5120', // 5 MB (dalam KB)
            ],
        ];
    }

    public function messages(): array
    {
        return [
            'file.required' => 'File bukti wajib diunggah.',
            'file.mimes'    => 'Format harus JPG, PNG, WEBP, atau PDF.',
            'file.max'      => 'Ukuran file maksimal 5 MB.',
        ];
    }
}
