<?php

namespace App\Http\Requests;

use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;

class ClientRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true;
    }

    public function rules(): array
    {
        $id = $this->route('client')?->id;

        return [
            'code'           => ['nullable', 'string', 'max:50', Rule::unique('clients')->ignore($id)],
            'name'           => ['required', 'string', 'max:255'],
            'type'           => ['sometimes', Rule::in(['INDIVIDU', 'KORPORAT', 'PEMERINTAH'])],
            'contact_person' => ['nullable', 'string', 'max:255'],
            'phone'          => ['nullable', 'string', 'max:50'],
            'email'          => ['nullable', 'email', 'max:255'],
            'address'        => ['nullable', 'string', 'max:500'],
            'npwp'           => ['nullable', 'string', 'max:50'],
            'is_active'      => ['sometimes', 'boolean'],
            'notes'          => ['nullable', 'string'],
        ];
    }
}
