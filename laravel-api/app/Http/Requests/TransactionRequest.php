<?php

namespace App\Http\Requests;

use App\Models\Category;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;
use Illuminate\Validation\Validator;

class TransactionRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true;
    }

    public function rules(): array
    {
        return [
            'type'           => ['required', Rule::in(['IN', 'OUT'])],
            'date'           => ['required', 'date'],
            'amount'         => ['required', 'numeric', 'min:0.01'],
            'category_id'    => ['required', 'exists:categories,id'],
            'client_id'      => ['nullable', 'exists:clients,id'],
            'project_id'     => ['nullable', 'exists:projects,id'],
            'payment_method' => ['sometimes', Rule::in(['TRANSFER', 'TUNAI', 'QRIS', 'LAINNYA'])],
            'receipt_number' => ['nullable', 'string', 'max:100'],
            'description'    => ['required', 'string', 'max:500'],
            'notes'          => ['nullable', 'string'],
        ];
    }

    /**
     * Pastikan tipe kategori sama dengan tipe transaksi:
     * transaksi IN wajib pakai kategori IN, transaksi OUT pakai kategori OUT.
     */
    public function withValidator(Validator $validator): void
    {
        $validator->after(function (Validator $v) {
            $categoryId = $this->input('category_id');
            $type       = $this->input('type');

            if ($categoryId && $type) {
                $category = Category::find($categoryId);
                if ($category && $category->type !== $type) {
                    $v->errors()->add(
                        'category_id',
                        'Kategori yang dipilih bertipe ' . ($category->type === 'IN' ? 'Pemasukan' : 'Pengeluaran')
                            . ', tidak cocok dengan transaksi ' . ($type === 'IN' ? 'Pemasukan.' : 'Pengeluaran.')
                    );
                }
            }
        });
    }

    public function messages(): array
    {
        return [
            'type.in'       => 'Tipe harus IN (Pemasukan) atau OUT (Pengeluaran).',
            'amount.min'    => 'Nominal harus lebih dari 0.',
        ];
    }
}
