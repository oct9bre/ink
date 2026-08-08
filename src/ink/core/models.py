from dataclasses import dataclass,field
from datetime import datetime
from uuid import UUID
import uuid
from .utils import slugify

@dataclass
class Note:
    title:str
    slug: str = field(init=False)
    extension:str = ".md"   
    space:str = "notes"

 
    def __post_init__(self):
        self.slug = f"{slugify(self.title)}{self.extension}"



@dataclass(slots=True)
class Log:
    content:str
    id: UUID = field(default_factory=uuid.uuid4)
    created_at: datetime = field(default_factory=datetime.now)
    space:str = "logs"


    


