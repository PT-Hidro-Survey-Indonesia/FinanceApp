<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Database\Eloquent\Relations\HasMany;

class Transaction extends Model
{
    use HasFactory;

    protected $fillable = [
        'number',
        'type',           // IN | OUT
        'date',
        'amount',
        'category_id',
        'client_id',
        'project_id',
        'payment_method',
        'receipt_number',
        'description',
        'notes',
        'created_by',
    ];

    protected $casts = [
        'date'   => 'date',
        'amount' => 'decimal:2',
    ];

    // ─── Relasi ──────────────────────────────────────────────────────
    public function category(): BelongsTo
    {
        return $this->belongsTo(Category::class);
    }

    public function client(): BelongsTo
    {
        return $this->belongsTo(Client::class);
    }

    public function project(): BelongsTo
    {
        return $this->belongsTo(Project::class);
    }

    public function creator(): BelongsTo
    {
        return $this->belongsTo(User::class, 'created_by');
    }

    public function attachments(): HasMany
    {
        return $this->hasMany(TransactionAttachment::class);
    }

    // ─── Scope ───────────────────────────────────────────────────────
    public function scopeIncome($query)
    {
        return $query->where('type', 'IN');
    }

    public function scopeExpense($query)
    {
        return $query->where('type', 'OUT');
    }

    // ─── Penomoran otomatis: IN-2026-0001 / OUT-2026-0001 ────────────
    public static function generateNumber(string $type): string
    {
        $prefix = $type === 'IN' ? 'IN' : 'OUT';
        $year   = now()->year;
        $like   = "{$prefix}-{$year}-%";

        // Nomor diberikan berurutan, jadi id terbesar = urutan terbesar.
        // Hindari fungsi string DB (SUBSTR) agar portabel lintas driver.
        $last = static::where('number', 'like', $like)
            ->orderByDesc('id')
            ->value('number');

        $next = 1;
        if ($last && preg_match('/(\d+)$/', $last, $m)) {
            $next = (int) $m[1] + 1;
        }

        return sprintf('%s-%d-%04d', $prefix, $year, $next);
    }
}
