"""Launch the ProofGuard MCP server over stdio."""

from pathlib import Path
import sys

# Spawned solver processes import this file without loading the MCP SDK.
if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from services.mcp_server.app import main

    main()
