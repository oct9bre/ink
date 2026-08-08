from pathlib import Path
from dataclasses import dataclass,field
from typing import ClassVar


# fzf with custom size and appearance
FZF_OPTIONS = [ 
        'fzf',
        '--height', '45%',          # 40% of terminal height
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
    
    Config the path to the model directory like: `~/.ink/notes`

    """

    namespace:str  # like notes or logs
    BASE_DIR: ClassVar[Path] = Path.home() / ".ink" # here where evryrhing start. the source folder.
    # base_dir:Path = Path.home() / ".ink" 
    pathdir:Path = field(init=False) # thw path to the namespace where it stores the models like ~/.ink/notes

    def __post_init__(self):
        self.pathdir = self.BASE_DIR / self.namespace
