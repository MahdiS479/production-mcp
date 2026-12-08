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


asyncio.run(main())