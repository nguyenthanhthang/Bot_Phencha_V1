def size_from_pct(equity, sl_price_dist, symbol_info, risk_pct):
    # chuyển sl_price_dist (đơn vị giá) → số "ticks"
    ticks = abs(sl_price_dist) / symbol_info.trade_tick_size
    loss_per_lot = ticks * symbol_info.trade_tick_value
    max_loss = equity * risk_pct/100.0
    lot = max_loss / max(loss_per_lot, 1e-9)
    # ép theo min/max/step
    step, vmin, vmax = symbol_info.volume_step, symbol_info.volume_min, symbol_info.volume_max
    lot = max(vmin, min(vmax, (lot//step)*step))
    return round(lot, 2)
