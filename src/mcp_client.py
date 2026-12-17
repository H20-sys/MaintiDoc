
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


BASE_DIR = Path(__file__).resolve().parent.parent


class MaintenanceMCPClient:

    def __init__(self):

        self.server_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "src.mcp_server"],
            cwd=str(BASE_DIR)
        )

    async def list_tools(self):
        """Recuperation des outils MCP disponibles."""

        async with stdio_client(
            self.server_params
        ) as (read, write):

            async with ClientSession(
                read, write
            ) as session:

                await session.initialize()

                result = await session.list_tools()

                return [
                    {
                        "name": tool.name,
                        "description": tool.description,
                        "schema": tool.inputSchema
                    }
                    for tool in result.tools
                ]

    async def call_tool(self, tool_name, arguments):
        """Execution d'un outil MCP."""

        async with stdio_client(
            self.server_params
        ) as (read, write):

            async with ClientSession(
                read, write
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    tool_name,
                    arguments=arguments
                )

                if result.isError:
                    raise RuntimeError(str(result.content))

                structured = getattr(
                    result,
                    "structuredContent",
                    None
                )

                if structured is not None:
                    return structured

                for content in result.content:

                    if hasattr(content, "text"):

                        try:
                            return json.loads(content.text)

                        except json.JSONDecodeError:
                            return {"result": content.text}

                return {"result": str(result.content)}

    async def get_equipment_history(self, equipment_id):

        return await self.call_tool(
            "get_equipment_history",
            {"equipment_id": equipment_id}
        )

    async def get_open_tickets(self, equipment_id):

        return await self.call_tool(
            "get_open_tickets",
            {"equipment_id": equipment_id}
        )

    async def create_ticket(
        self,
        equipment_id,
        title,
        description,
        approval_token
    ):

        return await self.call_tool(
            "create_ticket",
            {
                "equipment_id": equipment_id,
                "title": title,
                "description": description,
                "approval_token": approval_token
            }
        )


async def main():

    client = MaintenanceMCPClient()

    print("\n--- OUTILS MCP DISPONIBLES ---")

    tools = await client.list_tools()

    for tool in tools:
        print("-", tool["name"])

    print("\n--- HISTORIQUE EQ001 ---")

    history = await client.get_equipment_history(
        "EQ001"
    )

    print(json.dumps(
        history,
        indent=4,
        ensure_ascii=False
    ))

    print("\n--- TICKETS OUVERTS EQ001 ---")

    tickets = await client.get_open_tickets(
        "EQ001"
    )

    print(json.dumps(
        tickets,
        indent=4,
        ensure_ascii=False
    ))

    print("\n--- TEST EQUIPEMENT INEXISTANT ---")

    unknown = await client.get_equipment_history(
        "EQ999"
    )

    print(unknown)

    print("\n--- TEST CREATION SANS AUTORISATION ---")

    result = await client.create_ticket(
        equipment_id="EQ001",
        title="Controle hydraulique",
        description="Verification de la pompe",
        approval_token=""
    )

    print(result)


if __name__ == "__main__":
    asyncio.run(main())
