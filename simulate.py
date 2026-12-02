"""Run random order flow through the book and report basic market stats.

Usage: python simulate.py [n_orders] [seed]
"""
import random
import statistics
import sys
import time

from lob import OrderBook, Side


def simulate(n_orders: int = 100_000, seed: int = 42) -> dict:
    rng = random.Random(seed)
    ob = OrderBook()
    fair = 100.0
    live_ids: list[int] = []
    spreads: list[float] = []
    submitted = filled = 0

    start = time.perf_counter()
    for _ in range(n_orders):
        fair += rng.gauss(0, 0.02)  # fair value drifts as a random walk
        r = rng.random()
        side = Side.BUY if rng.random() < 0.5 else Side.SELL
        qty = rng.randint(1, 20)
        if r < 0.70:  # limit order placed near fair value
            offset = abs(rng.gauss(0, 0.25))
            price = round(fair - offset if side is Side.BUY else fair + offset, 2)
            price = round(price + (rng.random() < 0.15) * (0.3 if side is Side.BUY else -0.3), 2)  # some cross
            order, trades = ob.limit(side, qty, max(price, 0.01))
            if order.active:
                live_ids.append(order.order_id)
        elif r < 0.85:  # market order
            order, trades = ob.market(side, qty)
        else:  # cancel a random live order
            if live_ids:
                ob.cancel(live_ids.pop(rng.randrange(len(live_ids))))
            continue
        submitted += qty
        filled += sum(t.qty for t in trades)
        s = ob.spread()
        if s is not None:
            spreads.append(s)
    elapsed = time.perf_counter() - start

    return {
        "orders": n_orders,
        "trades": len(ob.trades),
        "fill_rate": filled / submitted,
        "avg_spread": statistics.mean(spreads),
        "median_spread": statistics.median(spreads),
        "orders_per_sec": n_orders / elapsed,
        "top_of_book": (ob.depth(Side.BUY, 3), ob.depth(Side.SELL, 3)),
    }


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
    for k, v in simulate(n, seed).items():
        print(f"{k:>15}: {v:,.4f}" if isinstance(v, float) else f"{k:>15}: {v}")
