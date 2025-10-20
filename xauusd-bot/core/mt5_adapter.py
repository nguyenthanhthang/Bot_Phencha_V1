"""
MT5 Adapter - Interface with MetaTrader 5
Handles initialization, symbol info, and order operations
"""

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class MT5Adapter:
    """MetaTrader 5 adapter for trading operations"""
    
    def __init__(self, login: int = None, password: str = None, server: str = None):
        self.login = login
        self.password = password
        self.server = server
        self.connected = False
        self.symbol_info = {}
        
    def initialize(self) -> bool:
        """Initialize MT5 connection"""
        try:
            if not mt5.initialize():
                logger.error(f"MT5 initialization failed: {mt5.last_error()}")
                return False
                
            if self.login and self.password and self.server:
                if not mt5.login(self.login, password=self.password, server=self.server):
                    logger.error(f"MT5 login failed: {mt5.last_error()}")
                    return False
                    
            self.connected = True
            logger.info("MT5 connection established successfully")
            return True
            
        except Exception as e:
            logger.error(f"MT5 initialization error: {e}")
            return False
    
    def shutdown(self):
        """Shutdown MT5 connection"""
        mt5.shutdown()
        self.connected = False
        logger.info("MT5 connection closed")
    
    def get_symbol_info(self, symbol: str) -> Optional[Dict]:
        """Get symbol information"""
        if symbol not in self.symbol_info:
            info = mt5.symbol_info(symbol)
            if info is None:
                logger.error(f"Symbol {symbol} not found")
                return None
            self.symbol_info[symbol] = info._asdict()
        return self.symbol_info[symbol]
    
    def get_account_info(self) -> Optional[Dict]:
        """Get account information"""
        account_info = mt5.account_info()
        if account_info is None:
            logger.error("Failed to get account info")
            return None
        return account_info._asdict()
    
    def get_current_price(self, symbol: str) -> Optional[Tuple[float, float]]:
        """Get current bid/ask prices"""
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error(f"Failed to get tick for {symbol}")
            return None
        return tick.bid, tick.ask
    
    def get_spread(self, symbol: str) -> Optional[float]:
        """Get current spread in points"""
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return None
        symbol_info = self.get_symbol_info(symbol)
        if symbol_info is None:
            return None
        return (tick.ask - tick.bid) / symbol_info['point']
    
    def order_send(self, request: Dict) -> Optional[Dict]:
        """Send order to MT5"""
        try:
            result = mt5.order_send(request)
            if result is None:
                logger.error(f"Order send failed: {mt5.last_error()}")
                return None
                
            result_dict = result._asdict()
            if result_dict['retcode'] != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Order failed with retcode: {result_dict['retcode']}")
                return None
                
            logger.info(f"Order sent successfully: {result_dict}")
            return result_dict
            
        except Exception as e:
            logger.error(f"Order send error: {e}")
            return None
    
    def order_modify(self, ticket: int, request: Dict) -> Optional[Dict]:
        """Modify existing order"""
        try:
            result = mt5.order_modify(ticket, **request)
            if result is None:
                logger.error(f"Order modify failed: {mt5.last_error()}")
                return None
                
            result_dict = result._asdict()
            if result_dict['retcode'] != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Order modify failed with retcode: {result_dict['retcode']}")
                return None
                
            logger.info(f"Order modified successfully: {result_dict}")
            return result_dict
            
        except Exception as e:
            logger.error(f"Order modify error: {e}")
            return None
    
    def order_close(self, ticket: int, volume: float = None) -> Optional[Dict]:
        """Close position by ticket"""
        try:
            position = mt5.positions_get(ticket=ticket)
            if not position:
                logger.error(f"Position {ticket} not found")
                return None
                
            position = position[0]
            symbol_info = self.get_symbol_info(position.symbol)
            if symbol_info is None:
                return None
                
            close_volume = volume if volume else position.volume
            close_type = mt5.ORDER_TYPE_SELL if position.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": position.symbol,
                "volume": close_volume,
                "type": close_type,
                "position": ticket,
                "comment": "Close position",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            if result is None:
                logger.error(f"Order close failed: {mt5.last_error()}")
                return None
                
            result_dict = result._asdict()
            if result_dict['retcode'] != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Order close failed with retcode: {result_dict['retcode']}")
                return None
                
            logger.info(f"Position closed successfully: {result_dict}")
            return result_dict
            
        except Exception as e:
            logger.error(f"Order close error: {e}")
            return None
    
    def get_positions(self, symbol: str = None) -> List[Dict]:
        """Get open positions"""
        try:
            if symbol:
                positions = mt5.positions_get(symbol=symbol)
            else:
                positions = mt5.positions_get()
                
            if positions is None:
                return []
                
            return [pos._asdict() for pos in positions]
            
        except Exception as e:
            logger.error(f"Get positions error: {e}")
            return []
    
    def get_deals(self, symbol: str = None, from_date: datetime = None, to_date: datetime = None) -> List[Dict]:
        """Get deal history"""
        try:
            if from_date is None:
                from_date = datetime.now() - timedelta(days=1)
            if to_date is None:
                to_date = datetime.now()
                
            deals = mt5.history_deals_get(from_date, to_date, group=symbol)
            if deals is None:
                return []
                
            return [deal._asdict() for deal in deals]
            
        except Exception as e:
            logger.error(f"Get deals error: {e}")
            return []

