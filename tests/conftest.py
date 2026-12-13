import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Los tests nunca escriben en el ledger real del repositorio.
os.environ.setdefault("LEXDOMUS_LEDGER", os.path.join(tempfile.mkdtemp(), "ledger.jsonl"))
