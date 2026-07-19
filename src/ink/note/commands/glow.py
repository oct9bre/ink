from ...core.models import Note
from ...core.render import display_error
import subprocess
from pathlib import Path

# ink read note-1
# ink glow "file.md"

# ink glow file

def glow_file(title:str):

    """Read and display a note in the terminal using Glow."""

    note = Note(title)
    command:list[str|Path] = ["glow",note.storage.file_path]

    try:
        # Check if glow is installed before trying to run it
        subprocess.run(["glow", "--version"], capture_output=True, check=True)
        
        # 1. Run Glow
        subprocess.run(command)
        
    except FileNotFoundError:
        display_error("'glow' is not installed! Install it from github.com/charmbracelet/glow")
    except subprocess.CalledProcessError:
        display_error("Glow encountered an error.")
    except Exception as e:
        display_error(str(e))
