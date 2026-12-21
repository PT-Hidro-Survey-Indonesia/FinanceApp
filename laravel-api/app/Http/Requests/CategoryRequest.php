<?php

namespace App\Http\Requests;

use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;

class CategoryRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true;
    }

    public function rules(): array
    {
        $id = $this->route('category')?->id;

        return [
            'code' => [
                'nullable', 'string', 'max:50',
                Rule::unique('categories')->ignore($id),
            ],
            'name' => [
                'required', 'string', 'max:255',
                Rule::unique('categories')->where(
                    fn ($q) => $q->where('type', $this->input('type'))
                )->ignore($id),
            ],
            'type'        => ['required', Rule::in(['IN', 'OUT'])],
            'description' => ['nullable', 'string', 'max:255'],
            'is_active'   => ['sometimes', 'boolean'],
        ];
    }

    public function messages(): array
    {
        return [
            'code.unique' => 'Kode kategori ini sudah dipakai.',
            'name.unique' => 'Kategori dengan nama & tipe ini sudah ada.',
            'type.in'     => 'Tipe harus IN (Pemasukan) atau OUT (Pengeluaran).',
        ];
    }
}
