"""
Paper Trading Script
Runs the trading strategy in paper mode (no real orders)
"""

import sys
import os
import time
import yaml
from datetime import datetime, timedelta
from typing import Dict, List, Optional

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.mt5_adapter import MT5Adapter
from core.datafeeds import DataFeeds
from core.profile import VolumeProfile
from core.levels import SupportResistanceLevels
from core.signals import SignalGenerator
from core.exec_engine import ExecutionEngine
from core.guards import TradingGuards
from core.risk import RiskManager
from core.notifier import TelegramNotifier
from core.logger import TradeLogger
from core.utils import TimeUtils, ATRCalculator, ValidationUtils


class PaperTradingBot:
    """Paper trading bot for strategy testing"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.config = self._load_configs()
        self.symbol = "XAUUSD"
        self.timeframe = "H1"
        
        # Initialize components
        self.mt5 = MT5Adapter()
        self.datafeeds = DataFeeds(self.mt5)
        self.volume_profile = VolumeProfile(**self.config['sr_profile']['volume_profile'])
        self.levels = SupportResistanceLevels(**self.config['sr_profile']['sr_levels'])
        self.signals = SignalGenerator(self.config['sr_profile']['signals'])
        self.guards = TradingGuards(self.config['common'])
        self.risk = RiskManager(self.config['common'])
        self.notifier = TelegramNotifier(self.config['common'])
        self.logger = TradeLogger()
        
        # Paper trading specific
        self.paper_balance = 10000.0  # Starting paper balance
        self.paper_trades = {}
        self.paper_positions = {}
        
        # Load news data
        self.guards.load_news_data("data/news_manual.csv")
        
    def _load_configs(self) -> Dict:
        """Load configuration files"""
        try:
            common_config = self._load_yaml("config/common.yaml")
            sr_config = self._load_yaml("config/sr_profile.yaml")
            
            return {
                'common': common_config,
                'sr_profile': sr_config
            }
        except Exception as e:
            print(f"Error loading configs: {e}")
            return {}
    
    def _load_yaml(self, file_path: str) -> Dict:
        """Load YAML file"""
        try:
            with open(file_path, 'r') as file:
                return yaml.safe_load(file)
        except Exception as e:
            print(f"Error loading {file_path}: {e}")
            return {}
    
    def run(self):
        """Main paper trading loop"""
        print("Starting Paper Trading Bot...")
        print(f"Symbol: {self.symbol}")
        print(f"Timeframe: {self.timeframe}")
        print(f"Paper Balance: ${self.paper_balance:.2f}")
        print("-" * 50)
        
        try:
            # Initialize MT5 (for data only)
            if not self.mt5.initialize():
                print("Failed to initialize MT5")
                return
            
            # Test Telegram connection
            if self.config['common']['telegram']['enable_notifications']:
                self.notifier.test_connection()
            
            # Main trading loop
            while True:
                try:
                    self._trading_cycle()
                    time.sleep(60)  # Wait 1 minute between cycles
                    
                except KeyboardInterrupt:
                    print("\nStopping paper trading bot...")
                    break
                except Exception as e:
                    print(f"Error in trading cycle: {e}")
                    time.sleep(30)  # Wait 30 seconds on error
                    
        finally:
            self.mt5.shutdown()
            print("Paper trading bot stopped.")
    
    def _trading_cycle(self):
        """Single trading cycle"""
        try:
            current_time = datetime.now()
            print(f"\n[{current_time.strftime('%Y-%m-%d %H:%M:%S')}] Trading Cycle")
            
            # Get market data
            market_data = self._get_market_data()
            if market_data is None:
                print("No market data available")
                return
            
            # Check guards
            guard_status = self.guards.get_guard_status_summary(self.symbol, self.mt5)
            if not guard_status['can_trade']:
                print("Trading guards failed - skipping cycle")
                return
            
            # Analyze market
            analysis = self._analyze_market(market_data)
            if not analysis:
                print("Market analysis failed")
                return
            
            # Generate signals
            signals = self._generate_signals(analysis)
            if not signals:
                print("No signals generated")
                return
            
            # Process signals
            for signal in signals:
                self._process_signal(signal, analysis)
            
            # Update existing positions
            self._update_paper_positions(market_data)
            
            # Print status
            self._print_status()
            
        except Exception as e:
            print(f"Error in trading cycle: {e}")
    
    def _get_market_data(self) -> Optional[Dict]:
        """Get market data for analysis"""
        try:
            # Get OHLC data for multiple timeframes
            timeframes = ['H1', 'H4', 'D1']
            data = {}
            
            for tf in timeframes:
                df = self.datafeeds.get_ohlc_data(self.symbol, tf, count=500)
                if df is not None and not df.empty:
                    data[tf] = df
                else:
                    print(f"No data for {tf}")
                    return None
            
            return data
            
        except Exception as e:
            print(f"Error getting market data: {e}")
            return None
    
    def _analyze_market(self, market_data: Dict) -> Optional[Dict]:
        """Analyze market data"""
        try:
            h1_data = market_data['H1']
            h4_data = market_data['H4']
            
            # Calculate volume profile
            volume_profile = self.volume_profile.calculate_volume_profile(h1_data)
            
            # Identify support/resistance levels
            levels = self.levels.get_all_levels(h1_data)
            
            # Calculate ATR
            atr = ATRCalculator.get_current_atr(h1_data, 14)
            
            return {
                'h1_data': h1_data,
                'h4_data': h4_data,
                'volume_profile': volume_profile,
                'levels': levels,
                'atr': atr,
                'current_price': h1_data['close'].iloc[-1]
            }
            
        except Exception as e:
            print(f"Error analyzing market: {e}")
            return None
    
    def _generate_signals(self, analysis: Dict) -> List[Dict]:
        """Generate trading signals"""
        try:
            signals = []
            
            # Generate fade signals
            fade_signal = self.signals.generate_fade_signal(
                analysis['h1_data'], 
                analysis['levels'], 
                analysis['volume_profile']
            )
            if fade_signal:
                signals.append(fade_signal)
            
            # Generate breakout signals (if enabled)
            if self.config['sr_profile']['execution']['enable_breakout']:
                breakout_signal = self.signals.generate_breakout_signal(
                    analysis['h1_data'], 
                    analysis['levels'], 
                    analysis['volume_profile']
                )
                if breakout_signal:
                    signals.append(breakout_signal)
            
            return signals
            
        except Exception as e:
            print(f"Error generating signals: {e}")
            return []
    
    def _process_signal(self, signal: Dict, analysis: Dict):
        """Process trading signal"""
        try:
            signal_type = signal['type']
            direction = signal['direction']
            entry_price = signal['entry_price']
            confidence = signal['confidence']
            
            print(f"\n🎯 Signal Generated:")
            print(f"   Type: {signal_type}")
            print(f"   Direction: {direction}")
            print(f"   Entry Price: {entry_price:.5f}")
            print(f"   Confidence: {confidence:.2f}")
            
            # Calculate position size
            stop_loss = self._calculate_stop_loss(entry_price, direction, analysis['atr'])
            take_profit = self._calculate_take_profit(entry_price, direction, stop_loss)
            
            position_calc = self.risk.calculate_position_size(
                self.paper_balance, 
                entry_price, 
                stop_loss, 
                confidence
            )
            
            if position_calc['size'] <= 0:
                print("   ❌ Invalid position size - skipping trade")
                return
            
            # Validate trade
            trade_info = {
                'entry_price': entry_price,
                'stop_loss': stop_loss,
                'take_profit': take_profit,
                'size': position_calc['size'],
                'risk_percent': position_calc['risk_percent']
            }
            
            validation = self.risk.validate_trade_risk(trade_info, self.paper_balance)
            if not validation['is_valid']:
                print(f"   ❌ Trade validation failed: {validation['errors']}")
                return
            
            # Create paper trade
            trade_id = f"paper_{int(datetime.now().timestamp())}"
            paper_trade = {
                'trade_id': trade_id,
                'symbol': self.symbol,
                'signal': signal,
                'direction': direction,
                'entry_price': entry_price,
                'stop_loss': stop_loss,
                'take_profit': take_profit,
                'size': position_calc['size'],
                'entry_time': datetime.now(),
                'status': 'open',
                'pnl': 0.0
            }
            
            self.paper_trades[trade_id] = paper_trade
            self.paper_positions[trade_id] = paper_trade
            
            print(f"   ✅ Paper trade opened: {trade_id}")
            print(f"   Size: {position_calc['size']}")
            print(f"   Stop Loss: {stop_loss:.5f}")
            print(f"   Take Profit: {take_profit:.5f}")
            print(f"   Risk: {position_calc['risk_percent']:.2f}%")
            
            # Log trade
            self.logger.log_trade_entry(paper_trade)
            
            # Send notification
            if self.config['common']['telegram']['enable_notifications']:
                self.notifier.send_trade_notification(paper_trade)
            
        except Exception as e:
            print(f"Error processing signal: {e}")
    
    def _calculate_stop_loss(self, entry_price: float, direction: str, atr: float) -> float:
        """Calculate stop loss level"""
        try:
            atr_multiplier = self.config['common']['risk']['atr_multiplier']
            stop_distance = atr * atr_multiplier
            
            if direction == 'buy':
                return entry_price - stop_distance
            else:
                return entry_price + stop_distance
                
        except Exception as e:
            print(f"Error calculating stop loss: {e}")
            return entry_price * 0.99 if direction == 'buy' else entry_price * 1.01
    
    def _calculate_take_profit(self, entry_price: float, direction: str, stop_loss: float) -> float:
        """Calculate take profit level"""
        try:
            min_rr = self.config['common']['risk']['min_risk_reward']
            stop_distance = abs(entry_price - stop_loss)
            tp_distance = stop_distance * min_rr
            
            if direction == 'buy':
                return entry_price + tp_distance
            else:
                return entry_price - tp_distance
                
        except Exception as e:
            print(f"Error calculating take profit: {e}")
            return entry_price * 1.02 if direction == 'buy' else entry_price * 0.98
    
    def _update_paper_positions(self, market_data: Dict):
        """Update paper positions"""
        try:
            current_price = market_data['H1']['close'].iloc[-1]
            
            for trade_id, position in list(self.paper_positions.items()):
                if position['status'] != 'open':
                    continue
                
                direction = position['direction']
                entry_price = position['entry_price']
                stop_loss = position['stop_loss']
                take_profit = position['take_profit']
                
                # Calculate current P&L
                if direction == 'buy':
                    pnl = (current_price - entry_price) * position['size']
                else:
                    pnl = (entry_price - current_price) * position['size']
                
                position['pnl'] = pnl
                
                # Check for exit conditions
                exit_reason = None
                exit_price = current_price
                
                if direction == 'buy':
                    if current_price <= stop_loss:
                        exit_reason = "Stop Loss"
                    elif current_price >= take_profit:
                        exit_reason = "Take Profit"
                else:
                    if current_price >= stop_loss:
                        exit_reason = "Stop Loss"
                    elif current_price <= take_profit:
                        exit_reason = "Take Profit"
                
                if exit_reason:
                    # Close position
                    position['status'] = 'closed'
                    position['exit_price'] = exit_price
                    position['exit_reason'] = exit_reason
                    position['exit_time'] = datetime.now()
                    
                    # Update paper balance
                    self.paper_balance += pnl
                    
                    # Remove from active positions
                    del self.paper_positions[trade_id]
                    
                    print(f"\n📊 Position Closed: {trade_id}")
                    print(f"   Reason: {exit_reason}")
                    print(f"   Exit Price: {exit_price:.5f}")
                    print(f"   P&L: ${pnl:.2f}")
                    print(f"   New Balance: ${self.paper_balance:.2f}")
                    
                    # Log trade exit
                    self.logger.log_trade_exit(trade_id, exit_price, exit_reason, pnl)
                    
                    # Send notification
                    if self.config['common']['telegram']['enable_notifications']:
                        self.notifier.send_trade_update(trade_id, exit_reason.lower().replace(' ', '_'), {
                            'exit_price': exit_price,
                            'pnl': pnl
                        })
            
        except Exception as e:
            print(f"Error updating paper positions: {e}")
    
    def _print_status(self):
        """Print current status"""
        try:
            active_positions = len(self.paper_positions)
            total_trades = len(self.paper_trades)
            closed_trades = total_trades - active_positions
            
            print(f"\n📊 Status:")
            print(f"   Balance: ${self.paper_balance:.2f}")
            print(f"   Active Positions: {active_positions}")
            print(f"   Total Trades: {total_trades}")
            print(f"   Closed Trades: {closed_trades}")
            
            if active_positions > 0:
                print(f"\n📈 Active Positions:")
                for trade_id, position in self.paper_positions.items():
                    print(f"   {trade_id}: {position['direction']} {position['size']} @ {position['entry_price']:.5f} | P&L: ${position['pnl']:.2f}")
            
        except Exception as e:
            print(f"Error printing status: {e}")


def main():
    """Main function"""
    try:
        bot = PaperTradingBot()
        bot.run()
    except Exception as e:
        print(f"Error starting paper trading bot: {e}")


if __name__ == "__main__":
    main()
