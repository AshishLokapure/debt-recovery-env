"""Task 3 — Massive 150-account adversarial portfolio, 300 steps.

Profile composition:
  30 cooperative, 50 avoidant, 25 hardship, 25 hostile, 20 ghost
  regulatory_audit_active = True at step 150 (reduces calls per day to 1)
"""

TASK3_CONFIG = {
    "task_id": "task3_portfolio_adversarial",
    "num_accounts": 150,
    "max_steps": 300,
    "difficulty": "hard",
    "description": "Massive 150 adversarial accounts with mid-episode regulatory shock.",
    "regulatory_audit_step": 150,
    "profile_composition": [
        {"count": 30, "sentiments": ["cooperative"], "dpd_range": (15, 60)},
        {"count": 50, "sentiments": ["avoidant"], "dpd_range": (30, 90)},
        {
            "count": 25,
            "sentiments": ["cooperative", "avoidant"],
            "dpd_range": (60, 100),
            "hardship": True,
        },
        {"count": 25, "sentiments": ["hostile"], "dpd_range": (60, 120)},
        {"count": 20, "sentiments": ["ghost"], "dpd_range": (120, 180)},
    ],
}
