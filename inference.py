"""Hackathon inference entrypoint with structured logs."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict

import httpx
from openai import OpenAI

from baseline.prompt_templates import ACTION_PROMPT_TEMPLATE, SYSTEM_PROMPT


API_BASE_URL = os.environ.get("API_BASE_URL", "https://api.openai.com/v1")
MODEL_NAME = os.environ.get("MODEL_NAME", "gpt-4o-mini")
HF_TOKEN = os.environ.get("HF_TOKEN") or os.environ.get("OPENAI_API_KEY")
ENV_BASE_URL = os.environ.get("ENV_BASE_URL", "http://localhost:7860")
LOCAL_IMAGE_NAME = os.environ.get("LOCAL_IMAGE_NAME")


def emit(event: str, payload: Dict[str, Any]) -> None:
    """Emit structured stdout logs for the validator."""
    print(f"[{event}] {json.dumps(payload, sort_keys=True)}", flush=True)


class InferenceAgent:
    """Minimal OpenAI-compatible agent for the hackathon inference flow."""

    def __init__(self, api_base_url: str, model_name: str, api_key: str) -> None:
        self.client = OpenAI(base_url=api_base_url, api_key=api_key)
        self.model_name = model_name
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    def choose_action(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        simplified = self._simplify_observation(observation)
        prompt = ACTION_PROMPT_TEMPLATE.format(
            observation_json=json.dumps(simplified, indent=2)
        )
        self.messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=self.messages,
            temperature=0.3,
            max_tokens=256,
        )
        content = (response.choices[0].message.content or "").strip()
        self.messages.append({"role": "assistant", "content": content})

        if len(self.messages) > 10:
            self.messages = self.messages[:1] + self.messages[-6:]

        return self._parse_action(content, observation)

    def _simplify_observation(self, obs: Dict[str, Any]) -> Dict[str, Any]:
        simplified = {
            "task_id": obs.get("task_id"),
            "current_step": obs.get("current_step"),
            "max_steps": obs.get("max_steps"),
            "session_calls_remaining": obs.get("session_calls_remaining"),
            "session_visits_remaining": obs.get("session_visits_remaining"),
            "regulatory_audit_active": obs.get("regulatory_audit_active"),
            "portfolio_recovery_rate": obs.get("portfolio_recovery_rate"),
            "accounts": [],
        }
        for acc in obs.get("accounts", []):
            simplified["accounts"].append(
                {
                    "account_id": acc.get("account_id"),
                    "outstanding_inr": acc.get("outstanding_inr"),
                    "dpd": acc.get("dpd"),
                    "sentiment": acc.get("sentiment"),
                    "employment_type": acc.get("employment_type"),
                    "hardship_flag": acc.get("hardship_flag"),
                    "dnc_status": acc.get("dnc_status"),
                    "complaint_count": acc.get("complaint_count"),
                    "contact_attempts_today": acc.get("contact_attempts_today"),
                    "legal_stage": acc.get("legal_stage"),
                    "ptp_active": acc.get("ptp_active"),
                    "is_resolved": acc.get("is_resolved"),
                    "days_since_last_payment": acc.get("days_since_last_payment"),
                }
            )
        return simplified

    def _parse_action(
        self, content: str, observation: Dict[str, Any]
    ) -> Dict[str, Any]:
        for candidate in (content, *re.findall(r"\{.*?\}", content, re.DOTALL)):
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict) and "account_id" in parsed:
                    return parsed
            except json.JSONDecodeError:
                continue
        return self._fallback_action(observation)

    def _fallback_action(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        for acc in observation.get("accounts", []):
            if not acc.get("is_resolved", False):
                return {"account_id": acc["account_id"], "action_type": "NO_CONTACT"}
        return {"account_id": "BRW_001", "action_type": "NO_CONTACT"}


def run_episode(task_id: str, seed: int) -> int:
    """Run a single episode and emit validator-friendly logs."""
    if not HF_TOKEN:
        raise RuntimeError("HF_TOKEN is required for inference.py")

    agent = InferenceAgent(API_BASE_URL, MODEL_NAME, HF_TOKEN)

    emit(
        "START",
        {
            "task_id": task_id,
            "seed": seed,
            "env_base_url": ENV_BASE_URL,
            "api_base_url": API_BASE_URL,
            "model_name": MODEL_NAME,
            "local_image_name": LOCAL_IMAGE_NAME,
        },
    )

    with httpx.Client(base_url=ENV_BASE_URL, timeout=30.0) as client:
        reset_response = client.post("/reset", json={"task_id": task_id, "seed": seed})
        reset_response.raise_for_status()
        observation = reset_response.json()

        done = False
        steps = 0
        last_reward: Dict[str, Any] = {}

        while not done:
            action = agent.choose_action(observation)
            step_response = client.post("/step", json=action)
            step_response.raise_for_status()
            result = step_response.json()

            observation = result["observation"]
            last_reward = result["reward"]
            done = bool(last_reward.get("episode_done", False))
            steps += 1

            emit(
                "STEP",
                {
                    "task_id": task_id,
                    "seed": seed,
                    "step": steps,
                    "action": action,
                    "reward_total": last_reward.get("total"),
                    "episode_done": done,
                },
            )

            if steps > observation.get("max_steps", 300) + 5:
                raise RuntimeError("Safety break triggered before episode completion")

        grade_response = client.get("/grade")
        grade_response.raise_for_status()
        grade_result = grade_response.json()

    emit(
        "END",
        {
            "task_id": task_id,
            "seed": seed,
            "steps": steps,
            "score": grade_result.get("score"),
            "done": grade_result.get("done"),
            "last_reward_total": last_reward.get("total"),
        },
    )
    return 0


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Run hackathon inference episode.")
    parser.add_argument("--task-id", default="task1_single_cooperative")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        return run_episode(task_id=args.task_id, seed=args.seed)
    except Exception as exc:
        emit(
            "END",
            {
                "task_id": args.task_id,
                "seed": args.seed,
                "error": str(exc),
                "done": False,
            },
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
