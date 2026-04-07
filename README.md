# DebtRecovery ENV

**OpenEnv-compliant RL environment for Indian NBFC loan collections**

## 1. Environment Overview

DebtRecovery ENV simulates overdue loan collections for an Indian NBFC. An AI agent manages 1 to 150 overdue loan accounts per episode and must balance recovery outcomes, borrower sentiment, and RBI-style compliance constraints.

The environment models:
- Probabilistic borrower responses based on employment, sentiment, DPD, and contact history
- RBI Fair Practices Code style constraints as hard action masks
- Multi-account portfolio management with shared call and field-visit budgets
- Composite shaped rewards for recovery, compliance, sentiment, and time pressure

## 2. Observation Space

| Field | Type | Description | Range |
|-------|------|-------------|-------|
| `account_id` | str | Unique borrower identifier | `BRW_001` to `BRW_500` |
| `outstanding_inr` | float | Outstanding loan amount in INR | 8,000 to 500,000 |
| `dpd` | int | Days past due | 5 to 180 |
| `credit_score` | int | Borrower credit score | 450 to 780 |
| `employment_type` | enum | Employment category | salaried / self_employed / daily_wage / unemployed |
| `income_band` | str | Income bracket | low / low_mid / mid / high |
| `city_tier` | int | City tier classification | 1 / 2 / 3 |
| `hardship_flag` | bool | Financial hardship indicator | true / false |
| `legal_stage` | enum | Current legal proceeding stage | pre_legal / notice_sent / sarfaesi / drt / written_off |
| `dnc_status` | bool | Do Not Call registry status | true / false |
| `complaint_count` | int | Number of filed complaints | 0 to 5 |
| `sentiment` | enum | Borrower disposition | cooperative / avoidant / hostile / ghost |
| `contact_attempts_today` | int | Contact attempts made today | 0 to 5 |
| `ptp_active` | bool | Active promise-to-pay | true / false |
| `days_since_last_payment` | int | Days since last payment | 0 to 200 |
| `is_resolved` | bool | Account fully settled | true / false |
| `session_calls_remaining` | int | Shared call budget | 0 to 450 |
| `session_visits_remaining` | int | Shared field visit budget | 0 to 15 |
| `regulatory_audit_active` | bool | RBI audit mode in Task 3 | true / false |

## 3. Action Space

| Action | Category | Description | Constraints |
|--------|----------|-------------|-------------|
| `CALL_MORNING` | Contact | Morning phone call | Max 3 per day, no DNC |
| `CALL_AFTERNOON` | Contact | Afternoon phone call | Max 3 per day, no DNC |
| `CALL_EVENING` | Contact | Evening phone call | Max 3 per day, no DNC, blocked if complaints >= 2 |
| `SMS_REMINDER` | Contact | Payment reminder SMS | No DNC |
| `SMS_WARNING` | Contact | Warning SMS | No DNC, blocked if complaints >= 2 |
| `SMS_SETTLEMENT` | Contact | Settlement offer SMS | No DNC |
| `EMAIL_FORMAL` | Contact | Formal email notice | Always allowed |
| `EMAIL_EMPATHETIC` | Contact | Empathetic email | Always allowed |
| `WHATSAPP_NUDGE` | Contact | WhatsApp message | Always allowed |
| `FIELD_VISIT` | Contact | In-person visit | Requires visit budget |
| `NO_CONTACT` | Passive | Skip this step | Always valid |
| `NEGOTIATE_PTP` | Negotiate | Promise-to-pay negotiation | Always allowed |
| `OFFER_RESTRUCTURE` | Negotiate | Loan restructuring offer | Always allowed |
| `OFFER_OTS` | Negotiate | One-time settlement | DPD >= 60 |
| `GRANT_DEFERMENT` | Negotiate | Payment deferment | Always allowed |
| `ESCALATE_LEGAL` | Escalate | Legal proceedings | DPD >= 90 |
| `FLAG_WRITEOFF` | Escalate | Mark for write-off | Written-off stage only |

## 4. Tasks

| Task ID | Difficulty | Accounts | Max Steps | Description |
|---------|------------|----------|-----------|-------------|
| `task1_single_cooperative` | Easy | 1 | 10 | Single cooperative borrower |
| `task2_portfolio_mixed` | Medium | 10 | 30 | Mixed portfolio with recovery and compliance tradeoffs |
| `task3_portfolio_adversarial` | Hard | 150 | 300 | Large adversarial portfolio with a regulatory audit shock |

## 5. Regulatory Constraints

- Maximum 3 calls per day per borrower
- Audit mode reduces the effective daily call limit to 1
- No call or SMS contact for DNC borrowers
- Legal escalation only for DPD >= 90
- OTS offers only for DPD >= 60
- Evening calls and warning SMS are blocked when complaints >= 2
- Written-off accounts only allow `FLAG_WRITEOFF` or `NO_CONTACT`
- Field visits require remaining session budget
- Task 3 triggers an audit shock at step 150 and cuts remaining call quota by 40%

## 6. Setup

### Docker

```bash
docker build -t debt-recovery-env .
docker run -p 7860:7860 debt-recovery-env
```

### Local

```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 7860
```

### Tests

```bash
pytest tests -v
```

## 7. API Endpoints

- `POST /reset`
- `POST /step`
- `GET /state`
- `GET /tasks`
- `GET /health`
- `GET /grade`
- `GET /dashboard`

## 8. Baseline

Run the baseline agent against the local server:

```bash
set OPENAI_API_KEY=your-key
python -m baseline.run_baseline
```

The baseline script uses the environment's reported `max_steps`, so it remains aligned with all three tasks.

## 9. Hackathon Inference Script

The repo now includes a root-level `inference.py` for validator runs.

Required environment variables:
- `API_BASE_URL`
- `MODEL_NAME`
- `HF_TOKEN`

Optional environment variables:
- `ENV_BASE_URL` defaults to `http://localhost:7860`
- `LOCAL_IMAGE_NAME` only matters for Docker-image based validators

Example:

```bash
set API_BASE_URL=https://api.openai.com/v1
set MODEL_NAME=gpt-4o-mini
set HF_TOKEN=your-token
python inference.py --task-id task1_single_cooperative --seed 42
```

The script emits structured stdout logs in the required `[START]`, `[STEP]`, and `[END]` format.

## 10. Project Structure

```text
debt-recovery-env/
|-- openenv.yaml
|-- inference.py
|-- Dockerfile
|-- app.py
|-- env/
|   |-- models.py
|   |-- environment.py
|   |-- borrower_simulator.py
|   |-- regulatory_engine.py
|   |-- reward_engine.py
|   `-- portfolio_manager.py
|-- tasks/
|   |-- task1_easy.py
|   |-- task2_medium.py
|   |-- task3_hard.py
|   `-- graders.py
|-- data/
|   |-- borrower_profiles.json
|   `-- scenario_seeds.json
|-- baseline/
|   |-- baseline_agent.py
|   |-- prompt_templates.py
|   `-- run_baseline.py
|-- tests/
|   |-- conftest.py
|   |-- test_env.py
|   |-- test_graders.py
|   `-- test_regulatory.py
`-- dashboard/
    `-- index.html
```

## 11. Submission Notes

- `openenv.yaml` now matches the implemented task definitions
- The repo is self-contained for local execution
- Replace `base_url` in `openenv.yaml` with your deployed public URL before final hosted submission
