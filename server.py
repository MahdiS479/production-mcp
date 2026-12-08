"""
Production data MCP server.

Exposes machine-log tools (OEE, bottlenecks, shift reports) to any MCP client,
such as Claude Code. Claude Code starts this file itself and talks to it over
stdin/stdout, so you never run it by hand during normal use.

Needs:  pip install "mcp[cli]"   (version 2.x)
"""

import csv
import logging
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "machine_log.csv")
REPORT_DIR = os.path.join(HERE, "reports")

# IMPORTANT: stdout is the channel to Claude Code. Never print() in this file.
# Log to stderr instead; Claude Code keeps it out of the conversation.
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
log = logging.getLogger("production")

mcp = MCPServer("production")


# ---------------------------------------------------------------------------
# Helpers (plain Python, not visible to Claude).
# Raise ToolError for problems Claude should read and react to; any other
# exception is hidden from Claude as a generic "Error executing tool".
# ---------------------------------------------------------------------------

def load_rows():
    with open(DATA_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find_row(machine, date):
    for row in load_rows():
        if row["machine"].lower() == machine.lower() and row["date"] == date:
            return row
    raise ToolError(f"No data for machine '{machine}' on {date}. Call list_machines to see what exists.")


def oee_for(row):
    planned = float(row["planned_minutes"])
    downtime = float(row["downtime_minutes"])
    run_time_s = (planned - downtime) * 60
    made = float(row["parts_made"])
    scrapped = float(row["parts_scrapped"])

    availability = (planned - downtime) / planned
    performance = float(row["ideal_cycle_s"]) * made / run_time_s
    quality = (made - scrapped) / made
    return {
        "machine": row["machine"],
        "date": row["date"],
        "availability_pct": round(availability * 100, 1),
        "performance_pct": round(performance * 100, 1),
        "quality_pct": round(quality * 100, 1),
        "oee_pct": round(availability * performance * quality * 100, 1),
        "downtime_minutes": int(downtime),
    }


# ---------------------------------------------------------------------------
# Tools: the docstring is the description Claude sees, the type hints
# become the input schema. No hand-written JSON needed.
# ---------------------------------------------------------------------------

@mcp.tool()
def list_machines() -> dict:
    """List every machine and every date that has data in the machine log.
    Call this first when you don't know which machines or dates exist."""
    rows = load_rows()
    return {
        "machines": sorted({r["machine"] for r in rows}),
        "dates": sorted({r["date"] for r in rows}),
    }


@mcp.tool()
def get_machine_log(date: str) -> list[dict]:
    """Return the raw machine-log rows for one date (YYYY-MM-DD).
    Columns: planned_minutes, downtime_minutes, ideal_cycle_s (ideal seconds
    per part), parts_made, parts_scrapped."""
    rows = [r for r in load_rows() if r["date"] == date]
    if not rows:
        raise ToolError(f"No rows for {date}. Call list_machines to see available dates.")
    return rows


@mcp.tool()
def calculate_oee(machine: str, date: str) -> dict:
    """Calculate OEE for one machine on one date (YYYY-MM-DD).
    Returns availability, performance, quality and OEE, all in percent.
    Use this instead of doing OEE maths yourself."""
    log.info("calculate_oee %s %s", machine, date)
    return oee_for(find_row(machine, date))


@mcp.tool()
def find_bottleneck(date: str) -> list[dict]:
    """Rank all machines on one date (YYYY-MM-DD), lowest OEE first.
    The first entry is the bottleneck candidate. Each entry includes the
    three OEE factors, so you can say which loss dominates."""
    rows = [r for r in load_rows() if r["date"] == date]
    if not rows:
        raise ToolError(f"No rows for {date}. Call list_machines to see available dates.")
    return sorted((oee_for(r) for r in rows), key=lambda x: x["oee_pct"])


@mcp.tool()
def oee_trend(machine: str) -> list[dict]:
    """Return OEE for one machine on every date in the log, oldest first.
    Use this to answer questions about whether a machine is getting better
    or worse over time."""
    rows = [r for r in load_rows() if r["machine"].lower() == machine.lower()]
    if not rows:
        raise ToolError(f"No data for machine '{machine}'. Call list_machines to see what exists.")
    return sorted((oee_for(r) for r in rows), key=lambda x: x["date"])


@mcp.tool()
def top_losses(date: str) -> list[dict]:
    """Convert each machine's OEE losses on one date (YYYY-MM-DD) into lost minutes:
    downtime (availability loss), slow running (performance loss) and scrap
    (quality loss). Sorted by total lost minutes, biggest first.
    Use this to say where the most production time went."""
    rows = [r for r in load_rows() if r["date"] == date]
    if not rows:
        raise ToolError(f"No rows for {date}. Call list_machines to see available dates.")
    result = []
    for r in rows:
        planned = float(r["planned_minutes"])
        downtime = float(r["downtime_minutes"])
        cycle_min = float(r["ideal_cycle_s"]) / 60
        made = float(r["parts_made"])
        scrapped = float(r["parts_scrapped"])
        slow = (planned - downtime) - cycle_min * made
        scrap = cycle_min * scrapped
        losses = {"downtime": downtime, "slow_running": slow, "scrap": scrap}
        result.append({
            "machine": r["machine"],
            "date": r["date"],
            "downtime_min": round(downtime, 1),
            "slow_running_min": round(slow, 1),
            "scrap_min": round(scrap, 1),
            "total_lost_min": round(downtime + slow + scrap, 1),
            "biggest_loss": max(losses, key=losses.get),
        })
    return sorted(result, key=lambda x: x["total_lost_min"], reverse=True)


@mcp.tool()
def write_shift_report(date: str, report_markdown: str) -> str:
    """Save a shift report for one date (YYYY-MM-DD) as a Markdown file.
    The file goes in the reports folder. Write the full report text yourself,
    based on figures from the other tools. Overwrites any earlier report for the same date."""
    os.makedirs(REPORT_DIR, exist_ok=True)
    safe_date = "".join(c for c in date if c.isdigit() or c == "-")
    path = os.path.join(REPORT_DIR, f"shift_report_{safe_date}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(report_markdown)
    log.info("wrote %s", path)
    return f"Saved {path}"


if __name__ == "__main__":
    mcp.run()  # stdio transport: talk to Claude Code over stdin/stdout