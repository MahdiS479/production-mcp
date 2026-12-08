import csv
import os

from mcp.server.mcpserver import MCPServer

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "machine_log.csv")

mcp = MCPServer("production")

def load_rows():
    with open(DATA_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

@mcp.tool()
def list_machines() -> dict:
    """List every machine and every date that has data in the machine log.
    call this first when you dont know which machines or dates exist"""
    rows = load_rows()
    return {
        "machines" : sorted({r["machine"]for r in rows}),
        "dates": sorted({r["date"]for r in rows}),
    }

if __name__ == "__main__":
    mcp.run()