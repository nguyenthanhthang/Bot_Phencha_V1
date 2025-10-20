import MetaTrader5 as mt5
from datetime import datetime
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class TradeMonitor:
    """Monitor trade events and send notifications"""
    
    def __init__(self, notifier, magic_numbers: List[int] = None):
        self.notifier = notifier
        self.magic_numbers = magic_numbers or []
        self._last_positions = {}  # ticket -> position data
        self._last_orders = {}     # ticket -> order data
        
    def add_magic_number(self, magic: int):
        """Add magic number to monitor"""
        if magic not in self.magic_numbers:
            self.magic_numbers.append(magic)
    
    def check_new_positions(self):
        """Check for new positions opened"""
        try:
            positions = mt5.positions_get() or []
            current_positions = {}
            
            for pos in positions:
                if pos.magic in self.magic_numbers:
                    current_positions[pos.ticket] = {
                        'ticket': pos.ticket,
                        'symbol': pos.symbol,
                        'type': pos.type,
                        'volume': pos.volume,
                        'price_open': pos.price_open,
                        'sl': pos.sl,
                        'tp': pos.tp,
                        'profit': pos.profit,
                        'magic': pos.magic,
                        'time': pos.time
                    }
            
            # Check for new positions
            for ticket, pos_data in current_positions.items():
                if ticket not in self._last_positions:
                    # New position opened
                    self._notify_trade_opened(pos_data)
            
            self._last_positions = current_positions
            
        except Exception as e:
            logger.error(f"Error checking new positions: {e}")
    
    def check_closed_positions(self):
        """Check for closed positions"""
        try:
            current_positions = {}
            positions = mt5.positions_get() or []
            
            for pos in positions:
                if pos.magic in self.magic_numbers:
                    current_positions[pos.ticket] = pos
            
            # Check for closed positions
            for ticket, last_pos in self._last_positions.items():
                if ticket not in current_positions:
                    # Position was closed
                    self._notify_trade_closed(last_pos)
            
            # Update last positions
            self._last_positions = {ticket: {
                'ticket': pos.ticket,
                'symbol': pos.symbol,
                'type': pos.type,
                'volume': pos.volume,
                'price_open': pos.price_open,
                'sl': pos.sl,
                'tp': pos.tp,
                'profit': pos.profit,
                'magic': pos.magic,
                'time': pos.time
            } for ticket, pos in current_positions.items()}
            
        except Exception as e:
            logger.error(f"Error checking closed positions: {e}")
    
    def _notify_trade_opened(self, pos_data):
        """Send notification for opened trade"""
        try:
            direction = "BUY" if pos_data['type'] == mt5.POSITION_TYPE_BUY else "SELL"
            
            self.notifier.send_trade_opened_simple(
                symbol=pos_data['symbol'],
                direction=direction,
                volume=pos_data['volume'],
                entry_price=pos_data['price_open'],
                ticket=pos_data['ticket'],
                magic=pos_data['magic']
            )
            
            logger.info(f"Trade opened notification sent: {pos_data['symbol']} {direction} {pos_data['volume']} lots")
            
        except Exception as e:
            logger.error(f"Error sending trade opened notification: {e}")
    
    def _notify_trade_closed(self, pos_data):
        """Send notification for closed trade"""
        try:
            direction = "BUY" if pos_data['type'] == mt5.POSITION_TYPE_BUY else "SELL"
            
            # Get current price for exit price
            tick = mt5.symbol_info_tick(pos_data['symbol'])
            exit_price = tick.bid if direction == "SELL" else tick.ask
            
            # Calculate duration
            duration = self._calculate_duration(pos_data['time'])
            
            self.notifier.send_trade_closed_simple(
                symbol=pos_data['symbol'],
                direction=direction,
                volume=pos_data['volume'],
                entry_price=pos_data['price_open'],
                exit_price=exit_price,
                profit=pos_data['profit'],
                ticket=pos_data['ticket'],
                duration=duration
            )
            
            logger.info(f"Trade closed notification sent: {pos_data['symbol']} {direction} P&L: ${pos_data['profit']:.2f}")
            
        except Exception as e:
            logger.error(f"Error sending trade closed notification: {e}")
    
    def _calculate_duration(self, open_time):
        """Calculate trade duration"""
        try:
            if isinstance(open_time, int):
                open_dt = datetime.fromtimestamp(open_time)
            else:
                open_dt = open_time
            
            duration = datetime.now() - open_dt
            hours = int(duration.total_seconds() // 3600)
            minutes = int((duration.total_seconds() % 3600) // 60)
            
            if hours > 0:
                return f"{hours}h {minutes}m"
            else:
                return f"{minutes}m"
        except:
            return "Unknown"
    
    def monitor(self):
        """Main monitoring loop - call this periodically"""
        self.check_new_positions()
        self.check_closed_positions()
