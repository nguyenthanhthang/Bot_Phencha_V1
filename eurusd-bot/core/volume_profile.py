import pandas as pd

def get_volume_profile_levels(df: pd.DataFrame, bins: int = 10, volume_column: str = 'tick_volume') -> list:
    """
    Tính toán các mức giá có volume profile nổi bật từ dữ liệu OHLC.
    
    Args:
        df (pd.DataFrame): Dữ liệu có chứa cột 'close' và volume.
        bins (int): Số khoảng chia để nhóm giá.
        volume_column (str): Cột volume sử dụng, mặc định là 'tick_volume'.

    Returns:
        list: Danh sách mức giá nổi bật (giá giữa khoảng có volume cao bất thường).
    """
    if df.empty or volume_column not in df.columns:
        return []

    try:
        price_range = pd.qcut(df['close'], q=bins, duplicates='drop')
        volume_clusters = df.groupby(price_range)[volume_column].sum()

        if volume_clusters.empty:
            return []

        vol_threshold = volume_clusters.mean() + volume_clusters.std()
        high_vol_clusters = volume_clusters[volume_clusters > vol_threshold]

        levels = []
        for interval in high_vol_clusters.index:
            if hasattr(interval, 'mid'):
                levels.append(interval.mid)
            else:
                levels.append((interval.left + interval.right) / 2)
        
        return sorted(levels)
    
    except Exception:
        return []
