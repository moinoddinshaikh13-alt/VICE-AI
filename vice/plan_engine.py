"""Structured, bounded task planning. Plans are proposals only and never execute actions."""
from dataclasses import dataclass, asdict
import re

ALLOWED = {"open_app", "read_file", "summarize_file", "search_files", "open_url"}
@dataclass(frozen=True)
class ActionStep:
    operation: str
    target: str
    reason: str

@dataclass(frozen=True)
class ActionPlan:
    request: str
    steps: tuple[ActionStep, ...]
    requires_approval: bool = True

class ConstrainedPlanner:
    """Extract only explicit supported intents; reject ambiguity and unsupported operations."""
    APP_ALIASES = {"notepad":"notepad", "calculator":"calculator", "file explorer":"file explorer", "task manager":"task manager"}
    def create(self, request: str) -> ActionPlan:
        text = str(request).strip()
        if not text or len(text) > 1000:
            raise ValueError("Describe a task in 1–1000 characters.")
        clauses = re.split(r"\s+(?:and then|then)\s+", text, flags=re.I)
        if len(clauses) > 5:
            raise ValueError("A plan may contain at most five steps.")
        steps=[]
        for clause in clauses:
            low=clause.lower().strip()
            match = re.fullmatch(r"(?:please\s+)?(?:open|launch|start)\s+(notepad|calculator|file explorer|task manager)", low)
            if match:
                app=match.group(1); steps.append(ActionStep("open_app", app, f"User explicitly requested opening {app}.")); continue
            raise ValueError("Unsupported or ambiguous step. Currently supported: explicitly open Notepad, Calculator, File Explorer, or Task Manager. Plans never run without separate approval.")
        return ActionPlan(text, tuple(steps))
    @staticmethod
    def to_dict(plan: ActionPlan):
        return {"request":plan.request,"requires_approval":True,"steps":[asdict(s) for s in plan.steps]}
