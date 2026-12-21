from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class CoffeeCreate(BaseModel):
    bean_name: str = Field(..., min_length=2, max_length=120, examples=["Kenya Nyeri AA"])
    roastery: str = Field(..., min_length=2, max_length=120, examples=["Five Elephant"])
    origin_country: str = Field(default="Unknown", max_length=80, examples=["Kenya"])
    brew_method: str = Field(..., min_length=2, max_length=60, examples=["Espresso"])
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 (poor) to 5 (exceptional)")
    tasting_notes: Optional[str] = Field(default=None, max_length=1000, examples=["Blackcurrant, grapefruit"])
    notes: Optional[str] = Field(default=None, max_length=1000, description="Alias for tasting_notes")


class CoffeeResponse(BaseModel):
    id: int
    bean_name: str
    roastery: str
    origin_country: str
    brew_method: str
    rating: int
    tasting_notes: Optional[str] = None
    created_at: datetime
