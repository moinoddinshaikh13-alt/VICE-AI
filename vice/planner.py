from dataclasses import dataclass
import re

@dataclass(frozen=True)
class PlannedStep:
    operation: str
    target: str
    description: str

@dataclass(frozen=True)
class TaskPlan:
    request: str
    steps: tuple

class TaskPlanner:
    """
    Conservative first planner. It only recognizes explicit launch intents
    for allowlisted applications; it never executes or approves anything.
    """
    APP_NAMES = ("file explorer", "task manager", "calculator", "notepad")

    def create_plan(self, request):
        text = request.strip().lower()
        if not text:
            raise ValueError("Please describe a task.")
        # Split simple conjunctions; do not infer unrelated operations.
        clauses = re.split(r"\s+(?:and then|then|and)\s+", text)
        steps = []
        for clause in clauses:
            matches = [name for name in self.APP_NAMES
                       if re.search(rf"\b(?:open|launch|start)\s+{re.escape(name)}\b", clause)]
            if len(matches) != 1:
                raise ValueError(
                    "I can currently plan only explicit 'open <allowlisted app>' steps. "
                    "Try: /plan open notepad and then open calculator"
                )
            app = matches[0]
            steps.append(PlannedStep(
                operation="open_application",
                target=app,
                description=f"Open {app}"
            ))
        if not steps:
            raise ValueError("No supported actions found.")
        return TaskPlan(request=request, steps=tuple(steps))
