import asyncio

async def work(id):
    print(f"Start {id}")
    await asyncio.sleep(1)
    print(f"End {id}")

asyncio.run(asyncio.gather(work(1), work(2)))
