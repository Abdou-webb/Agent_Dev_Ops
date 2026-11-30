import sys
from pathlib import Path

# les scripts ne sont pas un package -> on ajoute le dossier au path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
