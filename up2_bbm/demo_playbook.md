# PRISM Judge Demo Playbook

## 1. Start Services

1. Backend:

```bash
cd backend
uvicorn main:app --reload --port 8000
```

2. Frontend:

```bash
cd frontend
npm run dev
```

## 2. Verify Core Health

```bash
curl http://localhost:8000/prism/health
```

Expect `status: ok` and non-empty counters after running simulation steps.

## 3. QM Policy Evidence

```bash
curl http://localhost:8000/prism/lmcore/policy-logic
```

Checklist:
- `truth_table` has rows
- `min_expr` is present
- `gate_count_after < gate_count_before`
- `c_snippet` includes `ampe_tier_fw`
- `kmap_images` contains tier entries

Open one K-map directly:

```bash
curl http://localhost:8000/static/kmaps/ampe_tier_3.svg
```

## 4. LDPC Closed-Loop Evidence

```bash
curl "http://localhost:8000/prism/ldpc/status?limit=10"
```

Checklist:
- `mode` is one of `aggressive|nominal|robust|ultra_robust`
- `config` includes `code_rate`, `max_iter`, `quant_bits`
- `history` contains transitions as risk changes

## 5. UART OOB Demonstration

Generate a synthetic UART packet through API:

```bash
curl -X POST http://localhost:8000/prism/herald/uart-test \
  -H "Content-Type: application/json" \
  -d "{\"block_id\": 42}"
```

Check packet schema:

```bash
curl http://localhost:8000/prism/herald/oob-format
```

Checklist:
- `packet_size_bytes` is `20`
- field list includes `crc16_ccitt`
- auth mentions AES-GCM availability

## 6. Canonical ML Contract

Run unit test only for contract:

```bash
python -m pytest tests/test_ml_contract.py -q
```

Expected keys:
- `risk`
- `model_version`
- `confidence`
- `top_features`

## 7. Suggested Live Script (3-minute)

1. Open PRISM dashboard and run a few simulation steps.
2. Show QM panel with minimized logic + K-map links.
3. Query `/prism/ldpc/status` and highlight mode/config/history.
4. Fire `/prism/herald/uart-test` and show `/prism/herald/oob-format` schema.
5. Close with model-serving contract and test pass summary.
