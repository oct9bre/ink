from pathlib import Path
import os
import subprocess

def edit_file(file_path: Path):

    # 3. Fetch the system's default editor from environment variables
    # Fallback to 'nano' if $EDITOR is not set
    editor = os.environ.get("EDITOR", "nvim")

    print(f"🚀 Launching {editor}...")

    try:
        # 4. Launch the editor and pass the file path
        # subprocess.run suspends the Python script until the editor is closed
        subprocess.run([editor, str(file_path)], check=True)
        print("✅ Edits saved! Back to Python execution.")

    except FileNotFoundError:
        print(f"❌ Error: The editor '{editor}' was not found on your system.")
    except subprocess.CalledProcessError:
        print("⚠️ An error occurred while running the editor.")