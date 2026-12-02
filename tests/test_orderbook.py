from lob import OrderBook, Side


def test_resting_orders_set_bbo():
    ob = OrderBook()
    ob.limit(Side.BUY, 10, 99.0)
    ob.limit(Side.SELL, 10, 101.0)
    assert ob.best_bid() == 99.0
    assert ob.best_ask() == 101.0
    assert ob.spread() == 2.0
    assert ob.mid() == 100.0


def test_crossing_limit_trades_at_resting_price():
    ob = OrderBook()
    ob.limit(Side.SELL, 5, 100.0)
    _, trades = ob.limit(Side.BUY, 5, 102.0)
    assert len(trades) == 1
    assert trades[0].price == 100.0 and trades[0].qty == 5
    assert ob.best_ask() is None and ob.best_bid() is None


def test_price_priority():
    ob = OrderBook()
    ob.limit(Side.SELL, 5, 101.0)
    better, _ = ob.limit(Side.SELL, 5, 100.0)
    _, trades = ob.limit(Side.BUY, 5, 101.0)
    assert trades[0].sell_id == better.order_id


def test_time_priority_at_same_price():
    ob = OrderBook()
    first, _ = ob.limit(Side.BUY, 5, 100.0)
    ob.limit(Side.BUY, 5, 100.0)
    _, trades = ob.market(Side.SELL, 5)
    assert trades[0].buy_id == first.order_id


def test_partial_fill_rests_remainder():
    ob = OrderBook()
    ob.limit(Side.SELL, 3, 100.0)
    order, trades = ob.limit(Side.BUY, 10, 100.0)
    assert sum(t.qty for t in trades) == 3
    assert order.remaining == 7
    assert ob.best_bid() == 100.0
    assert ob.depth(Side.BUY) == [(100.0, 7)]


def test_market_order_walks_book():
    ob = OrderBook()
    ob.limit(Side.SELL, 5, 100.0)
    ob.limit(Side.SELL, 5, 101.0)
    _, trades = ob.market(Side.BUY, 8)
    assert [(t.price, t.qty) for t in trades] == [(100.0, 5), (101.0, 3)]
    assert ob.depth(Side.SELL) == [(101.0, 2)]


def test_market_order_remainder_discarded():
    ob = OrderBook()
    ob.limit(Side.SELL, 2, 100.0)
    order, trades = ob.market(Side.BUY, 5)
    assert sum(t.qty for t in trades) == 2
    assert ob.best_bid() is None  # market orders never rest


def test_cancel_removes_order():
    ob = OrderBook()
    order, _ = ob.limit(Side.BUY, 10, 99.0)
    assert ob.cancel(order.order_id)
    assert ob.best_bid() is None
    assert not ob.cancel(order.order_id)  # double cancel fails


def test_cancelled_order_is_skipped_in_matching():
    ob = OrderBook()
    first, _ = ob.limit(Side.SELL, 5, 100.0)
    second, _ = ob.limit(Side.SELL, 5, 100.0)
    ob.cancel(first.order_id)
    _, trades = ob.market(Side.BUY, 5)
    assert trades[0].sell_id == second.order_id


def test_non_crossing_limit_does_not_trade():
    ob = OrderBook()
    ob.limit(Side.SELL, 5, 101.0)
    _, trades = ob.limit(Side.BUY, 5, 100.0)
    assert trades == []
    assert ob.spread() == 1.0
