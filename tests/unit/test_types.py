from __future__ import annotations

import pytest
from pydantic import ValidationError

from wyckoff_cog.core.types import Symbol, Timeframe


class TestTimeframe:
    @pytest.mark.parametrize(
        ("tf", "seconds"),
        [
            (Timeframe.M1, 60),
            (Timeframe.M5, 300),
            (Timeframe.M15, 900),
            (Timeframe.H1, 3600),
            (Timeframe.H4, 14400),
            (Timeframe.D1, 86400),
            (Timeframe.W1, 604800),
        ],
    )
    def test_seconds(self, tf: Timeframe, seconds: int) -> None:
        assert tf.seconds == seconds


class TestSymbol:
    def test_canonical_uppercases(self) -> None:
        sym = Symbol(exchange="binance", base="btc", quote="usdt")
        assert sym.exchange == "BINANCE"
        assert sym.base == "BTC"
        assert sym.quote == "USDT"
        assert sym.pair == "BTC/USDT"
        assert sym.canonical == "BINANCE:BTC/USDT"
        assert str(sym) == "BINANCE:BTC/USDT"

    def test_strips_whitespace(self) -> None:
        sym = Symbol(exchange="  binance ", base="btc", quote="  usdt")
        assert sym.exchange == "BINANCE"
        assert sym.quote == "USDT"

    def test_blank_components_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Symbol(exchange="", base="btc", quote="usdt")
        with pytest.raises(ValidationError):
            Symbol(exchange="binance", base="   ", quote="usdt")

    def test_is_frozen(self) -> None:
        sym = Symbol(exchange="binance", base="btc", quote="usdt")
        with pytest.raises(ValidationError):
            sym.exchange = "kraken"  # type: ignore[misc]

    def test_hashable_and_equal(self) -> None:
        a = Symbol(exchange="binance", base="btc", quote="usdt")
        b = Symbol(exchange="BINANCE", base="BTC", quote="USDT")
        assert a == b
        assert hash(a) == hash(b)
        assert {a, b} == {a}
