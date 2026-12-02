# Limit Order Book & Matching Engine

A Python limit order book with price-time priority matching. It's the foundation for a market-making simulator I'm building on top of it.

## Features
- Limit and market orders, partial fills, cancels
- Price-time priority: the best price fills first, and at the same price the earliest order fills first
- Trades execute at the resting order's price
- Best bid/ask, spread, mid and depth queries
- A random order-flow simulator that reports fill rate, spread stats and throughput (~200k orders/sec)

## Run
```
pip install pytest
python -m pytest -q        # 10 tests
python simulate.py 100000  # simulation stats
```

## Design
- **Price levels:** a dict maps each price to a FIFO queue (`deque`) of orders. The queue order gives time priority.
- **Best price lookup:** one heap of prices per side. Bids are stored negated, because Python's `heapq` is a min-heap. This makes finding the best price O(1) and adding a new level O(log n).
- **Lazy cancels:** a cancel just marks the order inactive, which is O(1). Dead orders and empty levels are removed when they reach the top of the book.
- **Market orders:** they walk the book until they're filled or the other side runs out. Any unfilled remainder is discarded and never rests.

## Next
- A market-making agent that quotes around the mid, with inventory limits and PnL tracking
- Replaying real order flow data
