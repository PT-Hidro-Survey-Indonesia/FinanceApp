<?php

namespace App\Http\Requests;

use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;

class ProjectRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true;
    }

    public function rules(): array
    {
        $id = $this->route('project')?->id;

        return [
            'code'           => ['nullable', 'string', 'max:50', Rule::unique('projects')->ignore($id)],
            'name'           => ['required', 'string', 'max:255'],
            'client_id'      => ['nullable', 'exists:clients,id'],
            'status'         => ['sometimes', Rule::in(['AKTIF', 'SELESAI', 'BATAL'])],
            'start_date'     => ['nullable', 'date'],
            'end_date'       => ['nullable', 'date', 'after_or_equal:start_date'],
            'location'       => ['nullable', 'string', 'max:255'],
            'contract_value' => ['nullable', 'numeric', 'min:0'],
            'description'    => ['nullable', 'string'],
        ];
    }
}
