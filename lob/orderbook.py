"""Limit order book with a price-time priority matching engine.

Bids and asks are kept in heaps keyed by price (best price first). Each price
level holds a FIFO queue of resting orders, so earlier orders at the same price
fill first (time priority). Cancels are lazy: a cancelled order is marked dead
and skipped when it reaches the front of its queue.
"""
from __future__ import annotations

import heapq
import itertools
from collections import deque
from dataclasses import dataclass, field
from enum import Enum


class Side(Enum):
    BUY = "buy"
    SELL = "sell"


@dataclass
class Order:
    order_id: int
    side: Side
    qty: int
    price: float | None = None  # None = market order
    timestamp: int = 0
    remaining: int = field(init=False)
    active: bool = field(default=True, init=False)

    def __post_init__(self) -> None:
        if self.qty <= 0:
            raise ValueError("qty must be positive")
        if self.price is not None and self.price <= 0:
            raise ValueError("price must be positive")
        self.remaining = self.qty


@dataclass(frozen=True)
class Trade:
    buy_id: int
    sell_id: int
    price: float
    qty: int
    timestamp: int


class OrderBook:
    def __init__(self) -> None:
        # price -> deque of resting orders at that price
        self._levels: dict[Side, dict[float, deque[Order]]] = {Side.BUY: {}, Side.SELL: {}}
        # heaps of prices; bids stored negated so heapq (a min-heap) gives the highest bid
        self._bid_heap: list[float] = []
        self._ask_heap: list[float] = []
        self._orders: dict[int, Order] = {}
        self._clock = itertools.count()
        self._ids = itertools.count(1)
        self.trades: list[Trade] = []

    # ---------- public API ----------
    def limit(self, side: Side, qty: int, price: float) -> tuple[Order, list[Trade]]:
        order = Order(next(self._ids), side, qty, price, next(self._clock))
        trades = self._match(order)
        if order.remaining > 0:
            self._rest(order)
        return order, trades

    def market(self, side: Side, qty: int) -> tuple[Order, list[Trade]]:
        order = Order(next(self._ids), side, qty, None, next(self._clock))
        trades = self._match(order)
        order.active = False  # unfilled market remainder is discarded, never rests
        return order, trades

    def cancel(self, order_id: int) -> bool:
        order = self._orders.get(order_id)
        if order is None or not order.active:
            return False
        order.active = False
        del self._orders[order_id]
        return True

    def best_bid(self) -> float | None:
        self._clean(Side.BUY)
        return -self._bid_heap[0] if self._bid_heap else None

    def best_ask(self) -> float | None:
        self._clean(Side.SELL)
        return self._ask_heap[0] if self._ask_heap else None

    def spread(self) -> float | None:
        bid, ask = self.best_bid(), self.best_ask()
        return None if bid is None or ask is None else ask - bid

    def mid(self) -> float | None:
        bid, ask = self.best_bid(), self.best_ask()
        return None if bid is None or ask is None else (bid + ask) / 2

    def depth(self, side: Side, levels: int = 5) -> list[tuple[float, int]]:
        """Top price levels on one side as (price, total resting qty)."""
        book = self._levels[side]
        out = []
        for price in sorted(book, reverse=(side is Side.BUY)):
            qty = sum(o.remaining for o in book[price] if o.active)
            if qty:
                out.append((price, qty))
            if len(out) == levels:
                break
        return out

    # ---------- internals ----------
    def _rest(self, order: Order) -> None:
        book = self._levels[order.side]
        if order.price not in book:
            book[order.price] = deque()
            heap = self._bid_heap if order.side is Side.BUY else self._ask_heap
            heapq.heappush(heap, -order.price if order.side is Side.BUY else order.price)
        book[order.price].append(order)
        self._orders[order.order_id] = order

    def _clean(self, side: Side) -> None:
        """Pop dead orders and empty price levels off the top of one side."""
        heap = self._bid_heap if side is Side.BUY else self._ask_heap
        book = self._levels[side]
        while heap:
            price = -heap[0] if side is Side.BUY else heap[0]
            queue = book.get(price)
            while queue and not queue[0].active:
                queue.popleft()
            if queue:
                return
            heapq.heappop(heap)
            book.pop(price, None)

    def _match(self, incoming: Order) -> list[Trade]:
        opposite = Side.SELL if incoming.side is Side.BUY else Side.BUY
        trades: list[Trade] = []
        while incoming.remaining > 0:
            best = self.best_ask() if opposite is Side.SELL else self.best_bid()
            if best is None:
                break
            if incoming.price is not None:
                crosses = best <= incoming.price if incoming.side is Side.BUY else best >= incoming.price
                if not crosses:
                    break
            resting = self._levels[opposite][best][0]
            qty = min(incoming.remaining, resting.remaining)
            incoming.remaining -= qty
            resting.remaining -= qty
            buy, sell = (incoming, resting) if incoming.side is Side.BUY else (resting, incoming)
            trade = Trade(buy.order_id, sell.order_id, best, qty, next(self._clock))  # trades at resting price
            trades.append(trade)
            if resting.remaining == 0:
                resting.active = False
                del self._orders[resting.order_id]
        if incoming.remaining == 0:
            incoming.active = False
        self.trades.extend(trades)
        return trades
