from strategies.base import Strategy, Plan, PlanLeg
from strategies.multi_tf_trend_d1h4_m15 import MultiTFTrendD1H4M15, MultiTFTrendParams
from typing import Optional
import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime

class MultiTFTrendLive(Strategy):
    """Live trading version of Multi-Timeframe Trend Strategy"""
    
    name = "Multi-TF Trend D1H4M15"
    
    def __init__(self, cfg: dict, deps: dict):
        super().__init__(cfg, deps)
        
        # Initialize the backtest strategy with parameters
        params = MultiTFTrendParams(**cfg.get('params', {}))
        self.backtest_strategy = MultiTFTrendD1H4M15(params)
        
        # Get dependencies
        self.mt5 = deps.get('mt', mt5)
        self.symbol = deps.get('symbol', 'XAUUSDm')
        self.notifier = deps.get('notify')
        self.logger = deps.get('logger')
        
        # Risk management
        self.risk_config = cfg.get('risk', {})
        self.max_risk_per_trade = self.risk_config.get('max_risk_per_trade', 0.5)
        self.max_daily_risk = self.risk_config.get('max_daily_risk', 2.0)
        
        # State tracking
        self.last_signal_time = None
        self.current_position = None
        self.daily_risk_used = 0.0
        
    def plan(self, now) -> Optional[Plan]:
        """Generate trading plan based on current market conditions"""
        try:
            # Get current market data
            d1_data = self._get_timeframe_data('D1', 200)
            h4_data = self._get_timeframe_data('H4', 200) 
            m15_data = self._get_timeframe_data('M15', 200)
            
            if d1_data is None or h4_data is None or m15_data is None:
                return None
                
            # Prepare data for strategy
            df_dict = {
                'D1': d1_data,
                'H4': h4_data, 
                'M15': m15_data
            }
            
            # Run strategy analysis
            trades_df, signals_df = self.backtest_strategy.backtest(df_dict, export_signals=True)
            
            if len(signals_df) == 0:
                return None
                
            # Get the latest signal
            latest_signal = signals_df.iloc[-1]
            
            # Check if we should generate a new signal
            if self._should_generate_signal(latest_signal, now):
                return self._create_plan_from_signal(latest_signal)
                
        except Exception as e:
            if self.logger:
                self.logger.error(f"Error in plan generation: {e}")
            if self.notifier:
                self.notifier.send_error_notification(str(e), context="Multi-TF Trend Plan")
                
        return None
    
    def execute(self, now) -> None:
        """Execute the trading plan"""
        # This would be handled by the main execution engine
        pass
    
    def _get_timeframe_data(self, timeframe: str, bars: int) -> Optional[pd.DataFrame]:
        """Get market data for specified timeframe"""
        try:
            if timeframe == 'D1':
                mt5_timeframe = mt5.TIMEFRAME_D1
            elif timeframe == 'H4':
                mt5_timeframe = mt5.TIMEFRAME_H4
            elif timeframe == 'M15':
                mt5_timeframe = mt5.TIMEFRAME_M15
            else:
                return None
                
            rates = self.mt5.copy_rates_from_pos(self.symbol, mt5_timeframe, 0, bars)
            if rates is None or len(rates) == 0:
                return None
                
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df.set_index('time', inplace=True)
            df.columns = ['open', 'high', 'low', 'close', 'tick_volume', 'spread', 'real_volume']
            
            return df
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"Error getting {timeframe} data: {e}")
            return None
    
    def _should_generate_signal(self, signal, now) -> bool:
        """Check if we should generate a new signal"""
        # Check cooldown
        if self.last_signal_time and (now - self.last_signal_time).total_seconds() < 30:
            return False
            
        # Check daily risk limit
        if self.daily_risk_used >= self.max_daily_risk:
            return False
            
        # Check if we already have a position
        if self.current_position is not None:
            return False
            
        return True
    
    def _create_plan_from_signal(self, signal) -> Plan:
        """Create trading plan from signal"""
        side = "buy" if signal['side'] == "BUY" else "sell"
        
        # Calculate position size based on risk
        risk_amount = self.max_risk_per_trade
        stop_loss = signal.get('sl', 0)
        entry_price = signal.get('price', 0)
        
        # Calculate position size
        if stop_loss > 0:
            risk_per_unit = abs(entry_price - stop_loss) / entry_price
            position_size = risk_amount / risk_per_unit if risk_per_unit > 0 else 0.01
        else:
            position_size = 0.01  # Default minimum size
            
        # Create plan leg
        leg = PlanLeg(
            type="MARKET",
            price=entry_price,
            risk_pct=risk_amount
        )
        
        # Create plan
        plan = Plan(
            symbol=self.symbol,
            side=side,
            legs=[leg],
            shared_sl=stop_loss,
            tp=signal.get('tp', {}),
            meta={
                'strategy': self.name,
                'signal_time': signal['time'],
                'comment': signal.get('comment', 'MTF-entry')
            }
        )
        
        return plan
