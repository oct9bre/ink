import subprocess
from ...core.config import Config
from ...core.config import FZF_OPTIONS
from ..commands.glow import glow_file

def fuzzy_select():
    """Interactive fuzzy selection of notes (requires fzf)."""
    
    # Get all note names
    config = Config("notes")

    directory = config.pathdir

    note_list =  list(directory.glob(f"*md"))

    notes = [note.stem for note in note_list]
    
    # Pass to fzf
    result = subprocess.run(
        FZF_OPTIONS,
        input='\n'.join(notes),
        stdout=subprocess.PIPE,  # ✅ Capture the selection!
        stderr=None,  
        text=True
    )

    # Check if user selected something (returncode 0) and output isn't empty
    if result.returncode == 0:
        selected = result.stdout.strip()
        print(f"Selected: {selected}")
        glow_file(selected)

    else:
        # This happens if the user presses ESC or Ctrl+C in fzf
        print("Selection cancelled.")
