from pathlib import Path
from dataclasses import dataclass,field

# fzf with custom size and appearance
FZF_OPTIONS = [ 
        'fzf',
        '--height', '40%',          # 40% of terminal height
        '--layout', 'reverse',       # Show at top
        '--border', 'rounded',       # Nice border
        '--prompt', '📝 Select Note: ',  # Custom prompt
        '--preview', 'glow ~/.ink/notes/{}.md',  # Preview pane!
    ]
    
@dataclass
class Config:
    """
    This is Config Class which can do:

    Config directory name for the models like `notes` or `logs`

    Config where evryrhing start, the source folder. `~/.ink`
    
    Config the path to the model directory like: `~/.ink/note`

    """

    dir_name:str  # like notes or logs
    base_dir:Path = Path.home() / ".ink" # here where evryrhing start. the source folder.
    path_dir:Path = field(init=False) # thw path the directory model like ~/.ink/note

    def __post_init__(self):
        self.path_dir = self.base_dir / self.dir_name
