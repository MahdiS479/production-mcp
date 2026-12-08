import asyncio
import os
import sys

from mcp import Client, StdioServerParameters

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = StdioServerParameters(command=sys.executable, args=[os.path.join(HERE, "server.py")])


async def main():
    async with Client(SERVER) as client:
        tools = await client.list_tools()
        print("Tools the server offers:")
        for tool in tools.tools:
            print(f"  - {tool.name}: {tool.description.splitlines()[0]}")

        print("\nlist_machines():")
        result = await client.call_tool("list_machines", {})
        print(result.content[0].text)

        # Added in Step 4
        print("\ncalculate_oee('CNC-02', '2026-10-09'):")
        result = await client.call_tool("calculate_oee", {"machine": "CNC-02", "date": "2026-10-09"})
        print(result.content[0].text)

        print("\ncalculate_oee('CNC-99', '2026-10-09')  <- a machine that doesn't exist:")
        result = await client.call_tool("calculate_oee", {"machine": "CNC-99", "date": "2026-10-09"})
        print("  is_error =", result.is_error, "|", result.content[0].text)

        # Experiment tools
        print("\noee_trend('CNC-02'):")
        result = await client.call_tool("oee_trend", {"machine": "CNC-02"})
        print("\n".join(c.text for c in result.content))

        print("\ntop_losses('2026-10-07'):")
        result = await client.call_tool("top_losses", {"date": "2026-10-07"})
        print("\n".join(c.text for c in result.content))


asyncio.run(main())