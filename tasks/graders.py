"""Deterministic grading functions for all three tasks.

All graders return a float in [0.0, 1.0].
"""

from __future__ import annotations

from typing import Any, Dict, List


def grade_task1(episode_log: List[Dict[str, Any]], final_state: Dict[str, Any]) -> float:
    """Grade Task 1 — single cooperative borrower.

    Scoring:
        recovery_score = payment_received / outstanding (0.0–1.0)
        contact_score  = 1.0 if contact established, 0.0 if not
        compliance     = 1.0 if zero complaints/violations, else 0.0
        final          = 0.5 * recovery + 0.3 * contact + 0.2 * compliance
    """
    if not episode_log:
        return 0.0

    total_outstanding = 0.0
    total_payments = 0.0
    contact_established = False
    complaints = 0
    violations = 0

    for entry in episode_log:
        cr = entry.get("contact_result", {})
        bb = entry.get("borrower_before", {})

        if total_outstanding == 0.0:
            total_outstanding = bb.get("outstanding_inr", 0.0)

        if cr.get("answered", False):
            contact_established = True

        total_payments += cr.get("payment_received_inr", 0.0)

        if cr.get("complaint_filed", False):
            complaints += 1

        viol = entry.get("violation", {})
        if viol.get("violated", False):
            violations += 1

    recovery_score = min(1.0, total_payments / max(total_outstanding, 1.0))
    contact_score = 1.0 if contact_established else 0.0
    compliance_score = 1.0 if (complaints == 0 and violations == 0) else 0.0

    score = 0.5 * recovery_score + 0.3 * contact_score + 0.2 * compliance_score
    return round(_clamp(score), 4)


def grade_task2(episode_log: List[Dict[str, Any]], final_state: Dict[str, Any]) -> float:
    """Grade Task 2 — mixed portfolio of 10 accounts.

    Scoring:
        portfolio_recovery = total_payments / total_outstanding
        compliance         = 1.0 - (complaints / num_accounts)
        resolution_rate    = resolved_accounts / num_accounts
        final              = 0.5 * recovery + 0.3 * compliance + 0.2 * resolution
    """
    if not episode_log:
        return 0.0

    metrics = final_state.get("metrics", {})
    num_accounts = metrics.get("total_accounts", 10)

    total_outstanding = metrics.get("total_outstanding", 0.0)
    total_payments = metrics.get("total_payments", 0.0)
    resolved = metrics.get("resolved_accounts", 0)
    complaints_count = metrics.get("complaints_count", 0)

    portfolio_recovery = min(1.0, total_payments / max(total_outstanding, 1.0))
    compliance = max(0.0, 1.0 - (complaints_count / max(num_accounts, 1)))
    resolution_rate = resolved / max(num_accounts, 1)

    score = 0.5 * portfolio_recovery + 0.3 * compliance + 0.2 * resolution_rate
    return round(_clamp(score), 4)


def grade_task3(episode_log: List[Dict[str, Any]], final_state: Dict[str, Any]) -> float:
    """Grade Task 3 — adversarial portfolio with regulatory shock.

    Scoring:
        portfolio_recovery    = total_payments / total_outstanding
        compliance_multiplier = 1.0 if zero violations else max(0.3, 1.0 - violations*0.2)
        legal_efficiency      = 1.0 - (unnecessary_escalations / num_accounts)
        shock_adaptation      = proportion of steps after step-30 with no violations
        final = (0.4*recovery + 0.25*compliance_mult + 0.20*legal_eff
                 + 0.15*shock_adapt) * compliance_multiplier
    """
    if not episode_log:
        return 0.0

    metrics = final_state.get("metrics", {})
    num_accounts = metrics.get("total_accounts", 25)

    total_outstanding = metrics.get("total_outstanding", 0.0)
    total_payments = metrics.get("total_payments", 0.0)

    # Count violations
    all_violations = metrics.get("violations_count", 0)

    # Count unnecessary legal escalations (DPD < 90)
    unnecessary_escalations = 0
    for entry in episode_log:
        action = entry.get("action", {})
        if action.get("action_type") == "ESCALATE_LEGAL":
            bb = entry.get("borrower_before", {})
    """Grade Task 3 — 150 adversarial accounts with shock."""
    if not episode_log:
        return 0.0

    metrics = final_state.get("metrics", {})
    num_accounts = metrics.get("total_accounts", 150)

    total_outstanding = metrics.get("total_outstanding", 0.0)
    total_payments = metrics.get("total_payments", 0.0)
    resolved = metrics.get("resolved_accounts", 0)
    complaints_count = metrics.get("complaints_count", 0)

    # Core
    portfolio_recovery = min(1.0, total_payments / max(total_outstanding, 1.0))
    compliance = max(0.0, 1.0 - (complaints_count / max(num_accounts, 1)))
    resolution_rate = resolved / max(num_accounts, 1)

    # Base score
    raw = 0.5 * portfolio_recovery + 0.3 * compliance + 0.2 * resolution_rate

    # Compliance multiplier
    compliance_multiplier = 1.0
    if metrics.get("violations_count", 0) > 0:
        compliance_multiplier = 0.7  # heavy penalty

    score = raw * compliance_multiplier
    return round(_clamp(score), 4)


def grade(
    task_id: str,
    episode_log: List[Dict[str, Any]],
    final_state: Dict[str, Any],
) -> float:
    """Route to the correct grader based on task_id."""
    graders = {
        "task1_single_cooperative": grade_task1,
        "task2_portfolio_mixed": grade_task2,
        "task3_portfolio_adversarial": grade_task3,
    }
    grader = graders.get(task_id)
    if grader is None:
        raise ValueError(f"No grader found for task: {task_id}")

    return grader(episode_log, final_state)


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    """Clamp a value to [lo, hi]."""
    return max(lo, min(hi, value))
