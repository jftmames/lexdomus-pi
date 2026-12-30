import json, hashlib, threading, time
from pathlib import Path
from typing import Dict, Any, Optional


# Dos peticiones a la vez no deben leer el mismo último eslabón.
_LOCK = threading.Lock()


def _hash_record(rec: Dict[str, Any], prev_hash: Optional[str] = None) -> str:
    h = hashlib.sha256()
    payload = json.dumps({"rec": rec, "prev": prev_hash}, sort_keys=True).encode()
    h.update(payload)
    return h.hexdigest()


def last_hash(path: str) -> Optional[str]:
    """Hash del último registro del ledger (None si está vacío o no existe)."""
    p = Path(path)
    if not p.exists():
        return None
    last = None
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                last = line
    if last is None:
        return None
    try:
        return json.loads(last).get("hash")
    except Exception:
        return None


def append_log(path: str, record: Dict[str, Any], prev_hash: Optional[str] = None) -> str:
    """Añade un registro encadenado: cada hash incluye el del registro anterior.
    Si no se pasa prev_hash, se toma del final del fichero."""
    with _LOCK:
        if prev_hash is None:
            prev_hash = last_hash(path)
        record['ts'] = int(time.time())
        record['prev_hash'] = prev_hash
        h = _hash_record(record, prev_hash)
        record['hash'] = h
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return h


def verify_chain(path: str) -> bool:
    """Comprueba que ningún registro del ledger se ha alterado ni borrado."""
    prev, first = None, True
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            h = rec.pop("hash", None)
            if first:
                prev, first = rec.get("prev_hash"), False  # génesis: se acepta tal cual
            if rec.get("prev_hash") != prev or _hash_record(rec, prev) != h:
                return False
            prev = h
    return True
