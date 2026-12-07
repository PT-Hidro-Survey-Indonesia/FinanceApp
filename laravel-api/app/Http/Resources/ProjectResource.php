<?php

namespace App\Http\Resources;

use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

class ProjectResource extends JsonResource
{
    public function toArray(Request $request): array
    {
        return [
            'id'             => $this->id,
            'code'           => $this->code,
            'name'           => $this->name,
            'client_id'      => $this->client_id,
            'client'         => new ClientResource($this->whenLoaded('client')),
            'status'         => $this->status,
            'start_date'     => optional($this->start_date)->toDateString(),
            'end_date'       => optional($this->end_date)->toDateString(),
            'location'       => $this->location,
            'contract_value' => $this->contract_value,
            'description'    => $this->description,
            'created_at'     => $this->created_at,
            'updated_at'     => $this->updated_at,
        ];
    }
}
