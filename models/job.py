from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class Job(BaseModel):
    id: Optional[int] = None
    name: str
    url: str
    status: str  # running, queued, idle, failed
    progress: float = 0.0
    records: int = 0
    countries: int = 0
    schedule: str  # daily, weekly, custom, manual
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None