from fastapi import APIRouter

from ..content.scenarios import SCENARIOS
from ..schemas import ScenarioOut

router = APIRouter(prefix="/api", tags=["scenarios"])


@router.get("/scenarios", response_model=list[ScenarioOut])
def list_scenarios() -> list[ScenarioOut]:
    return [ScenarioOut(**{k: s.get(k) for k in ScenarioOut.model_fields}) for s in SCENARIOS]
