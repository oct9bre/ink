from ...core.storage import Storage
from ...core.config import Config
from ...core.models import Log
from ...core.render import display_success,display_error
from uuid import UUID
import uuid

def delete_logging(ID:UUID):
    # get from id

    config = Config("logs")
    
    storage = Storage("logging.txt",config.pathdir)
    pass        
