# Ostium FastAPI Trading Backend

A FastAPI backend that connects to Ostium via ostium-python-sdk and Alchemy RPC to stream market data and provide REST/WebSocket endpoints for trading applications.

## Features

- 🔌 Real-time market data streaming via WebSocket
- 📊 REST API for all trading operations
- 🗄️ PostgreSQL database with async SQLAlchemy
- 🚀 Redis pub/sub for real-time data distribution
- 📝 Comprehensive API documentation
- 🧪 Unit tests with pytest
- 🔒 Environment-based configuration

## Quick Start

### 1. Setup Environment

```bash
# Clone and setup
git clone <repo-url>
cd ostium
python3 setup.py

# Edit environment variables
cp .env.example .env
# Edit .env with your values
```

### 2. Environment Variables

Create `.env` file with:

```env
RPC_URL=https://eth-sepolia.g.alchemy.com/v2/YOUR_API_KEY
PRIVATE_KEY=your_private_key_here
DATABASE_URL=postgresql+asyncpg://user:password@localhost/ostium_db
REDIS_URL=redis://localhost:6379
```

### 3. Start Services

```bash
# Start PostgreSQL (macOS with Homebrew)
brew services start postgresql

# Start Redis
brew services start redis

# Or use Docker
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=password postgres
docker run -d -p 6379:6379 redis
```

### 4. Run Backend

```bash
# Activate virtual environment
source venv/bin/activate

# Start development server
python run_dev.py

# Or directly
python app.py
```

### 5. Test the API

```bash
# Run demo script
python demo.py

# Or test manually
curl http://localhost:8000/health
curl http://localhost:8000/docs  # OpenAPI documentation
```

## API Endpoints

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/docs` | OpenAPI documentation |
| POST | `/api/orders/create` | Create new order |
| POST | `/api/orders/close` | Close order |
| POST | `/api/orders/partial-close` | Partially close order |
| POST | `/api/orders/set-tp-sl` | Set take profit/stop loss |
| POST | `/api/orders/add-collateral` | Add collateral |
| POST | `/api/orders/remove-collateral` | Remove collateral |
| POST | `/api/orders/cancel` | Cancel order |
| GET | `/api/positions/{address}` | Get open positions |
| GET | `/api/orders/{address}` | Get open orders |
| GET | `/api/history/{address}` | Get order history |
| GET | `/api/balance/{address}` | Get balance |
| GET | `/api/fees/{feed_id}` | Get fees |

### WebSocket Endpoints

| Endpoint | Description |
|----------|-------------|
| `/ws/market` | Real-time market data stream |

## Example API Calls

### Create Order

```bash
curl -X POST "http://localhost:8000/api/orders/create" \
  -H "Content-Type: application/json" \
  -d '{
    "feed_id": "BTC/USD",
    "size": 1000.0,
    "is_long": true,
    "leverage": 10.0,
    "tp_price": 50000.0,
    "sl_price": 40000.0
  }'
```

### Get Balance

```bash
curl "http://localhost:8000/api/balance/0xYourWalletAddress"
```

### Get Fees

```bash
curl "http://localhost:8000/api/fees/BTC-USD"
```

### WebSocket Connection (JavaScript)

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/market');

ws.onmessage = function(event) {
    const data = JSON.parse(event.data);
    if (data.type === 'price_update') {
        console.log(`${data.feed_id}: $${data.price}`);
    }
};
```

## Testing

### Run Unit Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio

# Run tests
pytest test_ostium_client.py -v
```

### Manual Testing with Alchemy Sepolia

1. Get Sepolia ETH from faucet: https://sepoliafaucet.com/
2. Set up Alchemy account and get API key
3. Configure `.env` with Sepolia RPC URL
4. Run demo script to test order creation

## Development

### Project Structure

```
ostium/
├── app.py                 # FastAPI application
├── ostium_client.py       # Ostium SDK wrapper
├── models.py              # SQLAlchemy models
├── requirements.txt       # Dependencies
├── setup.py              # Setup script
├── run_dev.py            # Development server
├── demo.py               # Demo/test script
├── test_ostium_client.py # Unit tests
├── .env.example          # Environment template
└── README.md             # This file
```

### Adding New Features

1. Add new endpoints in `app.py`
2. Add corresponding functions in `ostium_client.py`
3. Update database models in `models.py` if needed
4. Add tests in `test_ostium_client.py`
5. Update API documentation

### SDK Integration Notes

⚠️ **Important**: The ostium-python-sdk method names and signatures may need adjustment based on the actual SDK implementation. Check these locations:

- `ostium_client.py`: All SDK method calls
- Import statement: `from ostium_python_sdk import OstiumClient`
- Initialization parameters in `OstiumClientWrapper.__init__()`

## Deployment

### Production Setup

1. Use production database (not SQLite)
2. Set up Redis cluster for high availability
3. Use environment variables for all secrets
4. Enable HTTPS with reverse proxy (nginx)
5. Set up monitoring and logging
6. Use Docker for containerization

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 8000

CMD ["python", "app.py"]
```

## Troubleshooting

### Common Issues

1. **SDK Import Error**: Verify ostium-python-sdk is installed correctly
2. **Database Connection**: Check PostgreSQL is running and credentials are correct
3. **Redis Connection**: Ensure Redis is running on specified port
4. **WebSocket Issues**: Check firewall settings and CORS configuration

### Logs

Check application logs for detailed error information:

```bash
# View logs in development
python app.py  # Logs will appear in console

# In production, configure proper logging
```

## Contributing

1. Fork the repository
2. Create feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit pull request

## License

MIT License - see LICENSE file for details