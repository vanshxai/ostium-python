# server.py
import os
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from dotenv import load_dotenv
from ostium_python_sdk import OstiumSDK, NetworkConfig
import time
import json
import websockets

# Load environment
load_dotenv(dotenv_path="/Users/mac/Desktop/buddy/ostium/.env")

RPC_URL = os.getenv("RPC_URL")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
OSTIUM_NETWORK = os.getenv("OSTIUM_NETWORK", "sepolia")

if OSTIUM_NETWORK.lower() == "sepolia" or OSTIUM_NETWORK.lower() == "testnet":
   config = NetworkConfig.testnet()
else:
    config = NetworkConfig.mainnet()


app = FastAPI(title="Ostium Broker API")

# Initialize SDK client
#ostium = OstiumSDK(OSTIUM_NETWORK, PRIVATE_KEY, RPC_URL, verbose=True)
ostium = OstiumSDK(config, PRIVATE_KEY, RPC_URL, verbose=True)
# -------------------
# Pydantic model
# -------------------
class CreateOrder(BaseModel):
    feed_id: str
    side: str
    size: float
    price: float | None = None
    order_type: str = "market"
    take_profit: float | None = None
    stop_loss: float | None = None


# -------------------
# REST endpoints
# -------------------
@app.get("/pairs")
async def get_pairs():
    """
    Return the list of tradable feeds/pairs
    """
    feeds = await ostium.get_formatted_pairs_details()
    return {"pairs": feeds}

# get pairs working great

# pairs socket

@app.websocket("/ws/pairs")
async def websocket_pairs(websocket: WebSocket):
    await websocket.accept()
    try:
        # send pairs data immediately when connected
        feeds = await ostium.get_formatted_pairs_details()
        feeds_clean = jsonable_encoder(feeds)
        await websocket.send_json({
                "type": "pairs update",
                "count": len(feeds_clean),
                "pairs": feeds_clean
        })       
        while True:
            data = await websocket.receive_text()
            #handle any client messages if needed    
    except WebSocketDisconnect:
        print("Client disconnected")



@app.get("/ticker/{feed_id}")
async def ticker(feed_id: str):
    """
    Return ticker info for a given pair (like BTC-USD or BTC_USD)
    """
    try:
        # Normalize feed_id like BTC/USD or BTC-USD → BTC, USD
        parts = feed_id.replace("_", "-").split("-")
        if len(parts) != 2:
            raise HTTPException(status_code=400, detail="Invalid pair format. Use BTC-USD or BTC_USD.")
        base, quote = parts[0].upper(), parts[1].upper()

        # Get the price JSON
        latest_price, _,_ = await ostium.price.get_price(base, quote)

        return {"pair": f"{base}/{quote}", "data": latest_price}

    except ValueError as e:
        # When no price found for the pair
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ticker working great
#web socket for ticker

@app.websocket("/ws/ticker/{feed_id}")
async def websocket_ticker(websocket: WebSocket, feed_id: str):
    await websocket.accept()
    try:
        # Normalize feed_id like BTC/USD or BTC-USD → BTC, USD
        parts = feed_id.replace("_", "-").split("-")
        if len(parts) != 2:
            await websocket.send_json({"error": "Invalid pair format. Use BTC-USD or BTC_USD."})
            return
        base, quote = parts[0].upper(), parts[1].upper()

        # send initial ticker data
        latest_price, _,_ = await ostium.price.get_price(base, quote)
        await websocket.send_json({
            "type": "ticker update",
            "feed_id":feed_id,
            "price": latest_price,
            "timestamp":time.time()
        })

        # continuous send updates
        while True:
            latest_price, _,_ = await ostium.price.get_price(base, quote)
            await websocket.send_json({
                "type": "ticker update",
                "feed_id":feed_id,
                "price": latest_price,
                "timestamp":time.time()
            })
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        print(f"Ticker client for {feed_id} disconnected")
    except Exception as e:
        print(f"Error in ticker WebSocket for {feed_id}: {e}")
        await websocket.send_json({"error": str(e)})


        


@app.post("/order")
async def create_order(o: CreateOrder):
    if o.side not in ("buy", "sell"):
        raise HTTPException(status_code=400, detail="side must be 'buy' or 'sell'")

    try:
        trade_params = {
            "asset_type": o.feed_id,
            "collateral": o.size,
            "direction": (o.side == "buy"),
            "order_type": o.order_type.upper(),
            "leverage": getattr(o, "leverage", 1),  # default to 1x leverage
        }

        result = await ostium.ostium.perform_trade(trade_params, at_price=o.price)
        
        if o.take_profit is not None or o.stop_loss is not None:
            await ostium.ostium.update_tp_sl(
                result.get("pair_id"),
                result.get("trade_index"),
                take_profit=o.take_profit,
                stop_loss=o.stop_loss
            )
        return {"success":True,"result":result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    

# create order working fine

@app.get("/orders/{trader_address}")
async def order_status(trader_address: str):
    try:
        status = await ostium.subgraph.get_open_trades(trader_address)
        return {"trader_address": trader_address, "open_trades": status}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/feeds")
async def get_feeds():
    """
    Return the list of feeds
    """
    feeds = await ostium.get_formatted_pairs_details(including_current_price_and_market_status=True)
    return {"count": len(feeds), "feeds":feeds}

# Define a request model for validation
class CloseTradeRequest(BaseModel):
    pair_id: int
    trade_index: int
    market_price: float
    close_percentage: float = 100
    trader_address: str | None = None


@app.post("/trades/close")
async def close_trade(request: CloseTradeRequest):
    """
    Closes a trade fully or partially for a given trading pair.
    """
    try:
    # Execute the close trade logic
        result = await ostium.ostium.close_trade(
            request.pair_id,
            request.trade_index,
            request.market_price,
        )

        return {
            "status": "success",
            "message": "Trade closed successfully",
            "result":result
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/trades/close/partial")
async def close_partial_trade(request: CloseTradeRequest):
    """
    Closes a trade partially (close_percentage < 100).
    """
    if request.close_percentage >= 100:
        raise HTTPException(status_code=400, detail="Use /trades/close for full closure.")
 
    try:
        # The SDK might not have direct partial close functionality
        # For partial closure, you might need to open an opposite position
        # of the corresponding size instead of using close_trade
        raise HTTPException(status_code=500, detail="Partial close functionality not directly supported by SDK. You may need to implement this by opening an opposite position of appropriate size.")
    except Exception as e:
         raise HTTPException(status_code=500, detail=str(e))
@app.post("/trades/orders/received")
async def orders_client(trader_address):
    uri = f"ws://localhost:8000/ws/orders/{trader_address}"
    try:
        async with websockets.connect(uri) as websocket:
            print(f"Connected to orders WebSocket for {trader_address}")
            while True:
                data = await websocket.recv()
                orders_data = json.loads(data)
                print(f"Received orders update for {trader_address}: {orders_data}")
    except websockets.exceptions.ConnectionClosed:
        print("Orders Connection closed by server")
    except Exception as e:
        print("Error in orders client", e)

# take profit rest api
@app.post("/trades/update-tp")
async def update_tp(pair_id: int,trade_index: int, tp_price: float):
    result = await ostium.ostium.update_tp(pair_id, trade_index, tp_price)
    return {"success": True, "result": result}

# stop loss rest api
@app.post("/trades/update-sl")
async def update_sl(pair_id: int, trade_index: int, sl_price: float):
    result = await ostium.ostium.update_sl(pair_id, trade_index, sl_price)
    return {"success": True, "result": result}

class AddCollateralRequest(BaseModel):
    paid_id: int
    trade_index: int
    collateral: float
    trader_address: str | None = None

@app.post("/trades/add-collateral")
async def add_collateral(pair_id: int, trade_index:int, collateral:float, trader_address: str = None):
    result = await ostium.ostium.add_collateral(pair_id, trade_index, collateral, trader_address=trader_address)
    return {"success": True, "result": result}

class RemoveCOllateralRequest(BaseModel):
    pair_id: int
    trade_index: int
    remove_amount: float

@app.post("/trades/remove-collateral")
async def remove_collateral(request: RemoveCOllateralRequest):
    result = await ostium.ostium.remove_collateral(request.pair_id,
                                                    request.trade_index, 
                                                    request.remove_amount
                                                    )
    return {"success": True, "result": result}

@ app.post("orders/cancel")
async def cancel_order(pair_id: int,trade_index: int, trader_address: str = None):
    result = await ostium.ostium.cancel_limit_order(pair_id, trade_index, trader_address=trader_address)
    return {"success": True, "result": result}

@app.post("/orders/update-limit")
async def update_limit_order(pair_id:int, index:int, price:float = None, tp: float = None, sl: float = None):
    result = await ostium.ostium.update_limit_order(pair_id, index, ostium.ostium.private_key, price=price, tp=tp, sl=sl)
    return {"success": True, "result": result}

@app.post("/orders/cancel-timeout")
async def cancel_timeout_orders(order_id:int, retry:bool = False, trader_address:str = None):
    result = await ostium.ostium.close_market_timeout(order_id, retry=retry, trader_address=trader_address)
    return {"success": True, "result": result}

@app.get("/balance")
async def get_main_balance():
    try:
        from web3 import Account
        account = Account.from_key(PRIVATE_KEY)
        address = account.address

        ether_balance,usdc_balance = await ostium.get_main_balance(address, refresh=True)
        return {
            "address": address,
            "ether_balance": ether_balance,
            "usdc_balance": usdc_balance
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    

@app.get("/positions/{address}")
async def get_open_positions(address: str):
    try:
        open_trades, _ = await ostium.get_open_trades(address)
        return {
            "address": address,
            "open_positions": open_trades
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/history/{address}")
async def get_order_history(address: str, limit: int = 10):
    try:
        history = await ostium.subgraph.get_recent_history(address, limit)
        return {
            "address": address,
            "order_history": history
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/fees/opening")
async def get_opening_fee(trade_size: float, leverage: float, pair_id: int):
    try:
        opening_fee = await ostium.ostium.get_opening_fee(trade_size, 
        leverage, pair_id)
        return {
            "trade_size": trade_size,
            "leverage": leverage,
            "pair_id": pair_id,
            "opening_fee": float(opening_fee)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/positions/{address}")
async def get_open_positions(address: str):
    try:
        open_trades, _ = await ostium.get_open_trades(address)
        return {
            "address": address,
            "open_positions": open_trades
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@app.get("/orders/open/{address}")
async def get_open_orders(address: str):
    try:
        open_orders = await ostium.subgraph.get_orders(address)
        return {
            "address": address,
            "open_orders": open_orders
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@app.get("/history/{address}")
async def get_order_history(address: str, limit: int = 10):
    try:
        history = await ostium.subgraph.get_recent_history(address, limit)
        return {
            "address": address,
            "order_history": history
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/fees/funding-rate/{pair_id}")
async def get_funding_rate(pair_id: int, period_hours: int = 24):
    try:
        acc_funding_long, acc_funding_short, funding_rate,target_funding_rate = await ostium.get_funding_rate_for_pair_id(pair_id, period_hours)
        return {
                "pair_id": pair_id,
                "period_hours": period_hours,
                "acc_funding_long": float(acc_funding_long),
                "acc_funding_short": float(acc_funding_short),
                "funding_rate_percent": funding_rate,
                "target_funding_rate_percent": target_funding_rate
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@app.get("/fees/target-funding-rate/{pair_id}")
async def get_target_funding_rate(pair_id: int):
    try:
        target_funding_rate = await ostium.get_target_funding_rate(pair_id)
        return {
            "pair_id": pair_id,
            "target_funding_rate": float(target_funding_rate)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@app.get("/fees/rollover-rate/{pair_id}")
async def get_rollover_rate(pair_id: int, period_hours: int = 24):
    try:
        rollover_rate = await ostium.get_rollover_rate_for_pair_id(pair_id, period_hours)
        return {
            "pair_id": pair_id,
            "period_hours": period_hours,
            "rollover_rate": float(rollover_rate)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/fees/opening")
async def get_opening_fee_calc(trade_size: float, leverage: float, pair_id: int):
    try:
        opening_fee = await ostium.ostium.get_opening_fee(trade_size, 
        leverage, pair_id)
        return {
            "trade_size": trade_size,
            "leverage": leverage, 
            "pair_id": pair_id,
            "opening_fee": float(opening_fee)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/fees/trade-metrics/{pair_id}/{trade_index}")
async def get_trade_metrics(pair_id: int, trade_index: int, trader_address: str = None):
    try:
        metrics = await ostium.get_open_trade_metrics(pair_id, trade_index, 
        trader_address)
        return {
                "pair_id": pair_id,
                "trade_index": trade_index,
                "metrics": metrics
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/balance/{address}")
async def get_balance(address: str):
    try:
        ether_balance, usdc_balance = await ostium.balance.get_balance(address, refresh=True)
        return {
                "address": address,
                "ether_balance": float(ether_balance),
                "usdc_balance": float(usdc_balance)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@app.get("/balance")
async def get_main_balance():
    try:
    # Get the public address from the private key
        from web3 import Account
        account = Account.from_key(PRIVATE_KEY)
        address = account.address
             
        ether_balance, usdc_balance = await ostium.balance.get_balance(address, refresh=True)
        return {
                "address": address,
                "ether_balance": float(ether_balance),
                "usdc_balance": float(usdc_balance)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/positions/{address}")
async def get_open_positions(address: str):
    try:
        open_trades, _ = await ostium.get_open_trades(address)
        return {
                "address": address,
                "open_positions": open_trades
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/balance/{address}")
async def get_balance(address: str):
    try:
        ether_balance, usdc_balance = await ostium.balance.get_balance(address, refresh=True)
        return {
            "address": address,
            "ether_balance": float(ether_balance),
            "usdc_balance": float(usdc_balance)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/orders/open/{address}")
async def get_open_orders(address: str):
    try:
        open_orders = await ostium.subgraph.get_orders(address)
        return {
            "address": address,
            "open_orders": open_orders
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -------------------
# WebSocket endpoint
# -------------------
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []
        self.pairs_subscribers = set()
        self.ticker_subscribers = {}
        self.order_subscribers = set()
        
    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active_connections.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active_connections:
            self.active_connections.remove(ws)

    async def broadcast(self, message):
        for conn in list(self.active_connections):
            try:
                await conn.send_json(message)
            except Exception:
                self.disconnect(conn)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
