# production-mcp

An MCP (Model Context Protocol) server in Python. It gives AI agents such as Claude Code access to a production machine log. Exact KPI maths (OEE, bottleneck ranking) happens in code, and the agent does the analysis and writing. You can ask plant-floor questions in plain language ("Which machine was the bottleneck on Friday, and why?"), and the agent answers with figures from the server's tools, not from its own estimates.

## Tools

| Tool | What it does |
| --- | --- |
| `list_machines()` | Lists every machine and date in the log |
| `get_machine_log(date)` | Returns the raw rows for one date |
| `calculate_oee(machine, date)` | Calculates availability, performance, quality and OEE for one machine on one date |
| `find_bottleneck(date)` | Ranks all machines on a date, lowest OEE first |
| `oee_trend(machine)` | Returns OEE for one machine on every date, oldest first |
| `top_losses(date)` | Converts each machine's losses into lost minutes (downtime, slow running, scrap), largest first. Based on the Six Big Losses idea from lean production. |
| `write_shift_report(date, report_markdown)` | Saves a Markdown shift report to `reports/` |

OEE is calculated the standard way:

- **Availability** = run time / planned time
- **Performance** = ideal cycle time × parts made / run time
- **Quality** = good parts / parts made
- **OEE** = availability × performance × quality

Errors are raised as `ToolError` with a clear message (for example, "Call list_machines to see what exists"), so the agent can read it and recover.

## Data

`machine_log.csv` covers one invented week (5 to 9 October 2026) for four machines: CNC-01, CNC-02, Press-01 and Welder-01.

```csv
date,machine,planned_minutes,downtime_minutes,ideal_cycle_s,parts_made,parts_scrapped
2026-10-05,CNC-01,480,30,42,595,9
```

## Setup (Windows)

Requires Python 3 and the MCP Python package, version 2.x:

```powershell
pip install "mcp[cli]"
```

Check that the server works without any model involved:

```powershell
python test_client.py
```

The repo includes a `.mcp.json`, so if you open Claude Code inside this folder it offers to enable the `production` server for you (approve it when asked). To register the server for all your folders instead:

```powershell
claude mcp add --transport stdio production python "$HOME\production-mcp\server.py"
claude mcp list
```

Then start `claude` and type `/mcp`. `production` should be listed as connected.

> On Windows PowerShell 5.1, leave out the `--` before `python` that many guides show. PowerShell strips it and the command fails.

## Example

> **Which machine was the bottleneck on 9 October, and which OEE factor is the biggest loss?**

Claude calls `find_bottleneck("2026-10-09")`, which returns:

| Machine | Availability | Performance | Quality | OEE | Downtime |
| --- | --- | --- | --- | --- | --- |
| CNC-02 | 70.8% | 84.4% | 96.3% | **57.6%** | 140 min |
| Press-01 | 90.6% | 89.7% | 97.1% | 78.9% | 45 min |
| Welder-01 | 94.8% | 92.3% | 98.6% | 86.2% | 25 min |
| CNC-01 | 96.9% | 94.1% | 98.7% | 90.0% | 15 min |

CNC-02 is the bottleneck at 57.6% OEE. Availability is its biggest loss, caused by 140 minutes of downtime. Over the week, CNC-02's OEE falls every day (82.4% → 57.6%) as its downtime rises, which suggests it needs a maintenance check before it fails completely.

The agent can also chain tools. For example, "Write a shift report for 9 October and save it" calls `find_bottleneck` and then `write_shift_report`.

## Files

| File | Purpose |
| --- | --- |
| `server.py` | The MCP server with all seven tools |
| `server1.py` | Step 1 version: a minimal server with a single tool |
| `test_client.py` | A small MCP client that tests the server without Claude: lists the tools, calls several of them and checks an error case |
| `machine_log.csv` | Sample machine data |
| `reports/` | Shift reports written by the server (not committed) |

## Notes

- Built for `mcp` 2.x, which uses `from mcp.server.mcpserver import MCPServer`. The old `mcp.server.fastmcp` import from version 1 doesn't work.
- `server.py` never calls `print()`. stdout carries the connection to the client, so the server logs to stderr instead.
- Claude Code starts the server once per session. After you change `server.py`, restart Claude Code.
