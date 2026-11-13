from fastapi import APIRouter, Query, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from app.core.gear_mapper import GearMapper, GearRecipe

router = APIRouter(prefix="/api/recipe", tags=["recipe"])
mapper = GearMapper()

class TuneRequest(BaseModel):
    gear: str
    feedback: str

@router.get("/fuzz")
def get_fuzz_recipe(gear: str = Query(default="guitar_rig", description="guitar_rig | ableton | kurzweil")):
    try:
        recipe = mapper.generate_fuzz_recipe(gear)
        return {
            "status": "success",
            "recipe": recipe
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/tune")
def tune_recipe(req: TuneRequest):
    try:
        base_recipe = mapper.generate_fuzz_recipe(req.gear)
        tuned_recipe = mapper.apply_feedback_tuning(base_recipe, req.feedback)
        return {
            "status": "success",
            "recipe": tuned_recipe,
            "adjustment_notes": tuned_recipe.adjustment_notes
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
