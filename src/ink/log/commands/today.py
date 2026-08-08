from ...core.utils import read_file
from ...core.storage import Storage
from ...core.config import Config

def show_output():

    config = Config("logs")

    storage = Storage("logging.txt",config.pathdir)

    return read_file(storage.filepath)