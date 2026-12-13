# Paquete para la capa de inquiry/deliberación
try:
    from .inquiry_engine import decompose_clause, in_scope
except Exception:
    decompose_clause = None
    in_scope = None

__all__ = ["decompose_clause", "in_scope"]
# Package init for verdiktia
