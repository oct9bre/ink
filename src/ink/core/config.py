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
    dir_name:str 
    base_dir:Path = Path.home() / ".ink"
    path_dir:Path = field(init=False)

    def __post_init__(self):
        self.path_dir = self.base_dir / self.dir_name
