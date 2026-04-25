from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class ScrapedData(BaseModel):
    id: Optional[int] = None
    linkedin_url: Optional[str] = None
    company_name: str
    contact_person: str
    job_title: str
    description: Optional[str] = None
    email: str
    phone: Optional[str] = None
    industry: Optional[str] = None
    location: str
    website_url: Optional[str] = None
    source: str
    employee_count: Optional[str] = None
    key_contact_emails: Optional[list[str]] = None
    extracted_at: Optional[datetime] = None
