<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\HasMany;

class Category extends Model
{
    use HasFactory;

    protected $fillable = [
        'code',        // kode unik jenis kategori, mis. EXP-SEWA-ALAT
        'name',
        'type',        // IN | OUT
        'description',
        'is_active',
    ];

    protected $casts = [
        'is_active' => 'boolean',
    ];

    public function transactions(): HasMany
    {
        return $this->hasMany(Transaction::class);
    }

    /** Scope: kategori pemasukan saja. */
    public function scopeIncome($query)
    {
        return $query->where('type', 'IN');
    }

    /** Scope: kategori pengeluaran saja. */
    public function scopeExpense($query)
    {
        return $query->where('type', 'OUT');
    }
}
