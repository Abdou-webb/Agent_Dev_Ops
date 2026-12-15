"""Create the local Compose secret once, without overwriting existing values."""
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
(root / "logs").mkdir(exist_ok=True)
env = root / ".env"
if not env.exists():
    with env.open("x", encoding="ascii") as out:
        out.write("AGENT_DB_PASSWORD=" + secrets.token_hex(32) + "\n")
