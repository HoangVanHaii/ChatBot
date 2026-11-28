import sys
import os
sys.path.insert(0, os.path.abspath("backend"))

import asyncio
from sqlalchemy import text
from app.db.database import async_engine

async def main():
    async with async_engine.begin() as conn:
        res = await conn.execute(text("SELECT id, content FROM chat_history WHERE content LIKE '%WebSocket%';"))
        rows = res.fetchall()
        print(f"Found {len(rows)} messages:")
        for r in rows:
            print(r)
        
        if rows:
            # Delete or update these messages
            del_res = await conn.execute(text("DELETE FROM chat_history WHERE content LIKE '%WebSocket%';"))
            print(f"Deleted {del_res.rowcount} messages from chat_history.")

if __name__ == "__main__":
    asyncio.run(main())

