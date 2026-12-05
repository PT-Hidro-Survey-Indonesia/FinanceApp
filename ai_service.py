"""
ai_service.py — Modul "Akuntan Profesional AI"
Multi-provider AI API Key Switcher untuk Sistem Akuntansi Hidrosurvey.id

Mendukung:
  - OpenAI (GPT-4o, GPT-4o-mini, GPT-3.5-turbo)
  - Google Gemini (gemini-2.5-flash, gemini-2.0-flash, gemini-1.5-pro)
  - Anthropic Claude (claude-sonnet-4-20250514, claude-3-5-sonnet)
  - DeepSeek (deepseek-chat, deepseek-reasoner)
  - Groq (llama-3.3-70b, mixtral-8x7b)
"""
import json
import urllib.request
import urllib.error
from database import get_db

# ─── PROVIDER REGISTRY ────────────────────────────────────────────────────────
PROVIDERS = {
    'openai': {
        'name': 'OpenAI',
        'base_url': 'https://api.openai.com/v1/chat/completions',
        'models': ['gpt-4o', 'gpt-4o-mini', 'gpt-3.5-turbo'],
        'default_model': 'gpt-4o-mini',
        'auth_header': 'Bearer',
    },
    'gemini': {
        'name': 'Google Gemini',
        'base_url': 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        'models': ['gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-1.5-pro', 'gemma-4-27b-it'],
        'default_model': 'gemini-2.5-flash',
        'auth_header': None,  # uses ?key= param
    },
    'anthropic': {
        'name': 'Anthropic Claude',
        'base_url': 'https://api.anthropic.com/v1/messages',
        'models': ['claude-sonnet-4-20250514', 'claude-3-5-sonnet-20241022'],
        'default_model': 'claude-sonnet-4-20250514',
        'auth_header': 'x-api-key',
    },
    'deepseek': {
        'name': 'DeepSeek',
        'base_url': 'https://api.deepseek.com/chat/completions',
        'models': ['deepseek-chat', 'deepseek-reasoner'],
        'default_model': 'deepseek-chat',
        'auth_header': 'Bearer',
    },
    'groq': {
        'name': 'Groq',
        'base_url': 'https://api.groq.com/openai/v1/chat/completions',
        'models': ['llama-3.3-70b-versatile', 'mixtral-8x7b-32768'],
        'default_model': 'llama-3.3-70b-versatile',
        'auth_header': 'Bearer',
    },
}


def get_active_api_key():
    """Ambil API key yang aktif dari database. Auto-switch ke key berikutnya jika gagal."""
    db = get_db()
    try:
        row = db.execute(
            "SELECT * FROM ai_api_keys WHERE is_active=1 ORDER BY priority ASC LIMIT 1"
        ).fetchone()
        if row:
            return dict(row)
        return None
    finally:
        db.close()


def get_all_api_keys():
    """Ambil semua API keys yang terdaftar."""
    db = get_db()
    try:
        rows = db.execute("SELECT * FROM ai_api_keys ORDER BY priority ASC, id ASC").fetchall()
        return [dict(r) for r in rows]
    finally:
        db.close()


def mark_key_failed(key_id):
    """Tandai key sebagai gagal, nonaktifkan, lalu aktifkan key berikutnya."""
    db = get_db()
    try:
        db.execute("UPDATE ai_api_keys SET is_active=0 WHERE id=?", (key_id,))
        # Cari key aktif berikutnya berdasarkan prioritas
        next_key = db.execute(
            "SELECT id FROM ai_api_keys WHERE is_active=0 AND id!=? ORDER BY priority ASC LIMIT 1",
            (key_id,)
        ).fetchone()
        if next_key:
            db.execute("UPDATE ai_api_keys SET is_active=1 WHERE id=?", (next_key['id'],))
        db.commit()
    finally:
        db.close()


def _build_system_prompt(accounts_context):
    """Bangun system prompt sebagai Akuntan Profesional AI Hidrosurvey."""
    return f"""Kamu adalah "Akuntan Profesional AI" untuk perusahaan Hidrosurvey.id, konsultan hidrogeologi spesialis air tanah.

TUGAS: Dari deskripsi situasi transaksi yang diberikan user, kamu harus menghasilkan entri jurnal akuntansi yang tepat (double-entry bookkeeping).

BAGAN AKUN YANG TERSEDIA:
{accounts_context}

ATURAN PENTING:
1. Total DEBIT harus SAMA DENGAN total KREDIT (double-entry).
2. Gunakan HANYA kode akun yang ada di daftar di atas.
3. Nominal harus dalam Rupiah (angka bulat, tanpa titik/koma).
4. Untuk setiap entri, tentukan apakah DEBIT atau KREDIT.
5. Berikan penjelasan singkat yang edukatif untuk pemula.

FORMAT RESPONS (WAJIB JSON VALID):
{{
  "description": "Keterangan jurnal yang ringkas",
  "journal_type": "UMUM",
  "entries": [
    {{"account_code": "1102", "account_name": "Bank BCA", "debit": 50000000, "credit": 0, "description": "Kas masuk via BCA"}},
    {{"account_code": "4103", "account_name": "Jasa Geolistrik VES & ERT", "debit": 0, "credit": 50000000, "description": "Pendapatan jasa"}}
  ],
  "explanation": "Penjelasan edukatif singkat tentang logika debit/kredit transaksi ini untuk pemula."
}}

JANGAN tambahkan teks apapun di luar JSON. Respons HARUS berupa JSON valid saja."""


def _call_openai_compatible(url, api_key, model, messages, timeout=30):
    """Panggil API yang kompatibel dengan format OpenAI (OpenAI, DeepSeek, Groq)."""
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 2000,
    }).encode('utf-8')

    req = urllib.request.Request(url, data=payload, method='POST')
    req.add_header('Content-Type', 'application/json')
    req.add_header('Authorization', f'Bearer {api_key}')

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    return data['choices'][0]['message']['content']


def _call_gemini(api_key, model, messages, timeout=30):
    """Panggil Google Gemini API."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    # Konversi format messages ke Gemini format
    system_text = ""
    user_text = ""
    for m in messages:
        if m['role'] == 'system':
            system_text = m['content']
        elif m['role'] == 'user':
            user_text = m['content']

    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": system_text}]},
        "contents": [{"parts": [{"text": user_text}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 2000}
    }).encode('utf-8')

    req = urllib.request.Request(url, data=payload, method='POST')
    req.add_header('Content-Type', 'application/json')

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    return data['candidates'][0]['content']['parts'][0]['text']


def _call_anthropic(api_key, model, messages, timeout=30):
    """Panggil Anthropic Claude API."""
    url = "https://api.anthropic.com/v1/messages"

    system_text = ""
    user_msgs = []
    for m in messages:
        if m['role'] == 'system':
            system_text = m['content']
        else:
            user_msgs.append({"role": m['role'], "content": m['content']})

    payload = json.dumps({
        "model": model,
        "max_tokens": 2000,
        "system": system_text,
        "messages": user_msgs,
        "temperature": 0.1,
    }).encode('utf-8')

    req = urllib.request.Request(url, data=payload, method='POST')
    req.add_header('Content-Type', 'application/json')
    req.add_header('x-api-key', api_key)
    req.add_header('anthropic-version', '2023-06-01')

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    return data['content'][0]['text']


def suggest_journal(user_prompt):
    """Fungsi utama: terima deskripsi transaksi, kembalikan saran jurnal dari AI.
    
    Auto-switch provider jika key gagal.
    Returns: dict dengan 'ok', 'data'/'error', 'provider', 'model'
    """
    # Ambil daftar akun
    db = get_db()
    try:
        accounts = db.execute(
            "SELECT code, name, type, normal_balance FROM accounts WHERE is_header=0 AND is_active=1 ORDER BY code"
        ).fetchall()
        accounts_context = "\n".join(
            f"  {a['code']} — {a['name']} (Tipe: {a['type']}, Normal: {a['normal_balance']})"
            for a in accounts
        )
    finally:
        db.close()

    system_prompt = _build_system_prompt(accounts_context)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    # Coba semua key aktif (auto-switch)
    db = get_db()
    try:
        all_keys = db.execute(
            "SELECT * FROM ai_api_keys WHERE is_active=1 ORDER BY priority ASC"
        ).fetchall()
        all_keys = [dict(k) for k in all_keys]
    finally:
        db.close()

    if not all_keys:
        return {'ok': False, 'error': 'Belum ada API key AI yang aktif. Silakan tambahkan di Pengaturan → AI Asisten.'}

    last_error = None
    for key_info in all_keys:
        provider = key_info['provider']
        model = key_info['model']
        api_key = key_info['api_key']

        try:
            if provider == 'gemini':
                raw = _call_gemini(api_key, model, messages)
            elif provider == 'anthropic':
                raw = _call_anthropic(api_key, model, messages)
            else:  # openai, deepseek, groq — semua kompatibel OpenAI
                prov_info = PROVIDERS.get(provider, PROVIDERS['openai'])
                url = prov_info['base_url']
                raw = _call_openai_compatible(url, api_key, model, messages)

            # Parse JSON dari respons
            # Bersihkan markdown code fences jika ada
            cleaned = raw.strip()
            if cleaned.startswith('```'):
                lines = cleaned.split('\n')
                # Hapus baris pertama (```json) dan terakhir (```)
                lines = [l for l in lines if not l.strip().startswith('```')]
                cleaned = '\n'.join(lines)

            result = json.loads(cleaned)
            return {
                'ok': True,
                'data': result,
                'provider': PROVIDERS.get(provider, {}).get('name', provider),
                'model': model,
            }

        except (urllib.error.HTTPError, urllib.error.URLError) as e:
            last_error = f"[{provider}/{model}] Network error: {str(e)}"
            continue
        except json.JSONDecodeError as e:
            last_error = f"[{provider}/{model}] AI respons tidak valid JSON: {str(e)}"
            continue
        except Exception as e:
            last_error = f"[{provider}/{model}] Error: {str(e)}"
            continue

    return {'ok': False, 'error': f'Semua API key gagal. Error terakhir: {last_error}'}
