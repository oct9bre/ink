from ink.core.models import Log
from ink.core.render import display_success,display_error




def get_logging(content:str):
    """
    How to use:
    ink log "Today was a great day"

    Output:
    ink today 

    20/07/2026 13:49 "Today was a great day"

    """
    logging = Log(content)
    if logging.saved:
        display_success(f"Log saved:{logging.storage.dir_path}")
    else: display_error("Coudlnd't save it.")
