import backtrader as bt

class EmaAtrRsiStrategy(bt.Strategy):
    """
    EMA Crossover with RSI Filter and ATR Trailing Stop Strategy.
    """
    params = (
        ('fast_period', 15),
        ('slow_period', 50),
        ('atr_multiplier', 2.0),
        ('rsi_period', 14),
        ('rsi_entry', 45),
        ('start_date', None),  # datetime.date object representing the start of active trading
        ('debug', False),
    )

    def log(self, txt, dt=None):
        """Logging function for this strategy"""
        if self.p.debug:
            dt = dt or self.datas[0].datetime.date(0)
            print(f"[{dt.isoformat()}] {txt}")

    def __init__(self):
        # Keep references to the close price
        self.dataclose = self.datas[0].close

        # Indicators
        self.fast_ema = bt.indicators.EMA(self.dataclose, period=self.p.fast_period)
        self.slow_ema = bt.indicators.EMA(self.dataclose, period=self.p.slow_period)
        self.rsi = bt.indicators.RSI(self.dataclose, period=self.p.rsi_period)
        self.atr = bt.indicators.ATR(self.datas[0], period=14)  # Standard 14-period ATR

        # Crossover indicator: 1.0 for crossing up, -1.0 for crossing down
        self.crossover = bt.indicators.CrossOver(self.fast_ema, self.slow_ema)

        # Track orders, entry price, and stop loss level
        self.order = None
        self.entry_price = None
        self.stop_price = None

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            # Buy/Sell order submitted/accepted by broker - Nothing to do
            return

        # Check if an order has been completed
        # Attention: broker could reject order if not enough cash
        if order.status in [order.Completed]:
            if order.isbuy():
                self.log(f"BUY EXECUTED, Price: {order.executed.price:.2f}, Cost: {order.executed.value:.2f}, Comm: {order.executed.comm:.2f}")
                self.entry_price = order.executed.price
                # Calculate initial stop loss based on the execution bar's ATR
                self.stop_price = order.executed.price - (self.p.atr_multiplier * self.atr[0])
                self.log(f"Initial Trailing Stop set at: {self.stop_price:.2f}")
            else:
                self.log(f"SELL EXECUTED, Price: {order.executed.price:.2f}, Cost: {order.executed.value:.2f}, Comm: {order.executed.comm:.2f}")
                self.entry_price = None
                self.stop_price = None

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log("Order Canceled/Margin/Rejected")

        # Write down: no pending order
        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f"TRADE PNL, GROSS: {trade.pnl:.2f}, NET: {trade.pnlcomm:.2f}")

    def next(self):
        # Check if we are in the warm-up period
        current_date = self.datas[0].datetime.date(0)
        if self.p.start_date and current_date < self.p.start_date:
            return

        # Check if an order is pending... if yes, we cannot send a second one
        if self.order:
            return

        # Check if we are in the market
        if not self.position:
            # We are not in the market, look for Buy Signal
            # 1. Golden Cross (Fast EMA crosses above Slow EMA)
            # 2. RSI is above the bullish momentum threshold
            if self.crossover[0] > 0 and self.rsi[0] > self.p.rsi_entry:
                self.log(f"BUY CREATE, Close: {self.dataclose[0]:.2f}, RSI: {self.rsi[0]:.2f}")
                # Keep track of the created order to avoid a double order
                self.order = self.buy()
        else:
            # We are in the market, check for Exit signals
            
            # 1. Update Trailing Stop Loss
            # The stop price can only move in our favor (up for a long position)
            current_stop = self.dataclose[0] - (self.p.atr_multiplier * self.atr[0])
            if self.stop_price is not None and current_stop > self.stop_price:
                self.stop_price = current_stop
                self.log(f"Trailing Stop updated to: {self.stop_price:.2f}")

            # 2. Check if close price has breached the trailing stop
            if self.stop_price is not None and self.dataclose[0] <= self.stop_price:
                self.log(f"SELL CREATE (Stop Loss Breached), Close: {self.dataclose[0]:.2f}, Stop Price: {self.stop_price:.2f}")
                self.order = self.close()
            # 3. Check for Dead Cross (Safety exit if trend reverses rapidly)
            elif self.crossover[0] < 0:
                self.log(f"SELL CREATE (Dead Cross), Close: {self.dataclose[0]:.2f}")
                self.order = self.close()
