from ink.core.models import Log
from ...core.storage import Storage
from ...core.config import Config
from ...core.utils import write_file
from ...core.utils import log_parser

# output = log_parser 


def get_logging(content:str):
    """
    How to use:
    ink log "Today was a great day"

    Output:
    ink today 

    20/07/2026 13:49 : Today was a great day 

    """
    logging = Log(content=content)

    config = Config(logging.space)

    storage = Storage("logging.txt",config.pathdir)
    
    storage.create_dir()
    storage.create_file()

    text = log_parser(logging.content,logging.created_at)

    if storage.file_exist():
        write_file(text,storage.filepath)



