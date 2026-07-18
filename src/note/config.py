from pathlib import Path

# The root directory for the ink application
APP_DIR = Path.home() / ".ink"

# The specific directory where notes are stored
NOTES_DIR = APP_DIR / "notes"

# fzf with custom size and appearance
FZF_OPTIONS = [ 
        'fzf',
        '--height', '40%',          # 40% of terminal height
        '--layout', 'reverse',       # Show at top
        '--border', 'rounded',       # Nice border
        '--prompt', '📝 Select Note: ',  # Custom prompt
        '--preview', 'glow ~/.ink/notes/{}.md',  # Preview pane!
    ]
    