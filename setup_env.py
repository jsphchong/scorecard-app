import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"

# Create the virtual environment
if not VENV.exists():
    print("Creating virtual environment...")
    subprocess.run(
        [sys.executable, "-m", "venv", str(VENV)],
        check=True
    )

# Locate the virtual environment's Python executable
candidates = [
    VENV / "Scripts" / "python.exe",
    VENV / "bin" / "python.exe",
    VENV / "bin" / "python"
]

python = next((p for p in candidates if p.exists()), None)

if python is None:
    raise RuntimeError("Virtual environment Python not found.")

# Install project dependencies
print("Installing dependencies...")

subprocess.run(
    [str(python), "-m", "pip", "install", "-r",
     str(ROOT / "requirements.txt")],
    check=True
)

print("Installation complete!")