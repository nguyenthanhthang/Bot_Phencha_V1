"""
Merge all MT5 data 2025 into single files
Gộp tất cả dữ liệu MT5 2025 thành các file duy nhất
"""
import pandas as pd
import os
from datetime import datetime

def merge_mt5_data():
    """Gộp tất cả dữ liệu MT5 2025"""
    print("=== Merging MT5 Data 2025 ===")
    
    # Tạo thư mục merged
    os.makedirs('data/merged_mt5_2025', exist_ok=True)
    
    # Các timeframe cần gộp
    timeframes = ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']
    
    for tf in timeframes:
        print(f"\nMerging {tf} data...")
        
        # Tìm tất cả file của timeframe này
        data_dir = 'data/real_mt5_2025'
        files = []
        
        for file in os.listdir(data_dir):
            if file.startswith(f'XAUUSDm_{tf}_') and file.endswith('.csv'):
                files.append(os.path.join(data_dir, file))
        
        if not files:
            print(f"  No {tf} files found")
            continue
        
        # Sắp xếp file theo thời gian
        files.sort()
        
        # Gộp tất cả file
        merged_data = []
        
        for file in files:
            try:
                df = pd.read_csv(file, index_col=0)
                if not df.empty:
                    merged_data.append(df)
                    print(f"  Added {file}: {len(df)} bars")
            except Exception as e:
                print(f"  Error reading {file}: {e}")
        
        if merged_data:
            # Gộp tất cả DataFrame
            final_df = pd.concat(merged_data, ignore_index=False)
            
            # Sắp xếp theo thời gian
            final_df = final_df.sort_index()
            
            # Loại bỏ duplicate
            final_df = final_df[~final_df.index.duplicated(keep='first')]
            
            # Lưu file gộp
            output_file = f'data/merged_mt5_2025/XAUUSDm_{tf}_2025_Complete.csv'
            final_df.to_csv(output_file)
            
            print(f"  Merged {tf}: {len(final_df)} bars -> {output_file}")
            print(f"  Date range: {final_df.index[0]} to {final_df.index[-1]}")
        else:
            print(f"  No data to merge for {tf}")
    
    # Tạo file summary
    print(f"\n=== Creating Summary ===")
    summary_data = []
    
    for tf in timeframes:
        file_path = f'data/merged_mt5_2025/XAUUSDm_{tf}_2025_Complete.csv'
        if os.path.exists(file_path):
            try:
                df = pd.read_csv(file_path, index_col=0)
                summary_data.append({
                    'timeframe': tf,
                    'file': file_path,
                    'bars': len(df),
                    'start_date': df.index[0] if len(df) > 0 else None,
                    'end_date': df.index[-1] if len(df) > 0 else None,
                    'price_range': f"{df['low'].min():.2f} - {df['high'].max():.2f}" if len(df) > 0 else "N/A",
                    'file_size_mb': os.path.getsize(file_path) / (1024*1024)
                })
            except Exception as e:
                print(f"Error reading {file_path}: {e}")
    
    # Lưu summary
    summary_df = pd.DataFrame(summary_data)
    summary_df.to_csv('data/merged_mt5_2025/SUMMARY.csv', index=False)
    
    print(f"\n=== Merge Complete ===")
    print(f"Files created in: data/merged_mt5_2025/")
    print(f"Summary:")
    for _, row in summary_df.iterrows():
        print(f"  {row['timeframe']}: {row['bars']} bars, {row['file_size_mb']:.1f}MB")
    
    # Tạo file ZIP để dễ gửi
    print(f"\n=== Creating ZIP file ===")
    import zipfile
    
    zip_filename = 'data/MT5_Data_2025_Complete.zip'
    with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk('data/merged_mt5_2025'):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, 'data/merged_mt5_2025')
                zipf.write(file_path, arcname)
    
    print(f"ZIP file created: {zip_filename}")
    print(f"File size: {os.path.getsize(zip_filename) / (1024*1024):.1f}MB")
    
    return zip_filename

if __name__ == "__main__":
    zip_file = merge_mt5_data()
    print(f"\n✅ Complete! You can now share: {zip_file}")
