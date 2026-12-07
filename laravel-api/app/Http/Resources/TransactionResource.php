<?php

namespace App\Http\Resources;

use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

class TransactionResource extends JsonResource
{
    public function toArray(Request $request): array
    {
        return [
            'id'             => $this->id,
            'number'         => $this->number,
            'type'           => $this->type,
            'type_label'     => $this->type === 'IN' ? 'Pemasukan' : 'Pengeluaran',
            'date'           => optional($this->date)->toDateString(),
            'amount'         => $this->amount,
            'category_id'    => $this->category_id,
            'category'       => new CategoryResource($this->whenLoaded('category')),
            'client_id'      => $this->client_id,
            'client'         => new ClientResource($this->whenLoaded('client')),
            'project_id'     => $this->project_id,
            'project'        => new ProjectResource($this->whenLoaded('project')),
            'payment_method' => $this->payment_method,
            'receipt_number' => $this->receipt_number,
            'description'    => $this->description,
            'notes'          => $this->notes,
            'created_by'       => $this->created_by,
            'creator'          => $this->whenLoaded('creator', fn () => [
                'id'   => $this->creator?->id,
                'name' => $this->creator?->name,
            ]),
            'attachments_count' => $this->whenCounted('attachments'),
            'attachments'      => TransactionAttachmentResource::collection($this->whenLoaded('attachments')),
            'created_at'       => $this->created_at,
            'updated_at'     => $this->updated_at,
        ];
    }
}
