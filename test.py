import asyncio
import websockets
import websockets.exceptions
import json
    

async def pairs_client():
    uri = "ws://localhost:8000/ws/pairs"
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected to pairs WebSocket")
            while True:
                data = await websocket.recv()
                pairs_data = json.loads(data)
                print("Received pairs update:", pairs_data)

    except websockets.exceptions.ConnectionClosed:
        print("Pairs Connection closed by server")
    except KeyboardInterrupt:
        print("Keyboard interrupt")
    except Exception as e:
        print("Error in pairs client", e)


async def ticker_client():
    feed_id = "BTC_USD"
    uri = f"ws://localhost:8000/ws/ticker/{feed_id}"
    try:
        async with websockets.connect(uri) as websocket:
            print(f"Connected to ticker WebSocket for {feed_id}")
            while True:
                data = await websocket.recv()
                ticker_data = json.loads(data)
                print(f"Received ticker update for {feed_id}: {ticker_data}")
    except websockets.exceptions.ConnectionClosed:
        print("Ticker Connection closed by server")
    except Exception as e:
        print("Error in ticker client", e)

async def order():
    trader_address = "YOUR_TRADER_ADDRESS" # replace it with your trader address
    uri = f"ws://localhost:8000/ws/orders/{trader_address}"
    try:
        async with websockets.connect(uri) as websocket:
            print(f"Connected to orders WebSocket for {trader_address}")
            while True:
                data = await websocket.recv()
                orders_data = json.loads(data)
                print(f"Order update for {trader_address}: {orders_data}")
                # Handle order updates here
    except websockets.exceptions.ConnectionClosed:
        print("Orders Connection closed by server")
    except Exception as e:
        print("Error in orders client", e)

async def orders():
    trader_address = "YOUR_TRADER_ADDRESS" # replace it with your trader address
    uri = f"ws://localhost:8000/ws/orders/{trader_address}"
    try:
        async with websockets.connect(uri) as websocket:
            print(f"Connected to orders WebSocket for {trader_address}")
            while True:
                data = await websocket.recv()
                orders_data = json.loads(data)
                print(f"Order update for {trader_address}: {orders_data}")
                # Handle order updates here
    except websockets.exceptions.ConnectionClosed:
        print("Orders Connection closed by server")
    except Exception as e:
        print("Error in orders client", e)

# order close socket

import aiohttp

async def close_order():
    async with aiohttp.ClientSession() as session:
        url = "http://localhost:8000/orders/close"
        data = {
            "pair_id": 1,
            "trade_index": 0,
            "market_price": 10000,
}
        async with session.post(url, json=data) as response:
            response_data = await response.json()
            print("close trade result:",response_data)

async def main():
    await asyncio.gather(
        pairs_client(),
        ticker_client(),
        order(),
        orders()
    )

if __name__ == "__main__":
    asyncio.run(main())


    