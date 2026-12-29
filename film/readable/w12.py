import sys
from x3d_mcp.validation import validate, semantic
import inspect

print(
    [n for n in dir(validate) if "valid" in n.lower()],
    [n for n in dir(semantic) if "diag" in n.lower() or "check" in n.lower()][:20],
)
