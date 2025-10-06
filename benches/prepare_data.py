#!/usr/bin/env python3
"""
Split the large flight dataset into many smaller CSV files for concurrent read benchmarking.

This creates realistic test data showing where io_uring excels: reading many files concurrently.
"""

import pandas as pd
from pathlib import Path
import sys

DATA_DIR = Path(__file__).parent / "data"
INPUT_FILE = DATA_DIR / "flight_data_2024.csv"
OUTPUT_DIR = DATA_DIR / "flight_splits"

def main():
    if not INPUT_FILE.exists():
        print(f"❌ Error: {INPUT_FILE} not found!")
        print(f"   Download from: https://www.kaggle.com/datasets/hrishitpatil/flight-data-2024")
        print(f"   Place it in: {DATA_DIR}/")
        sys.exit(1)

    print(f"📂 Loading flight data from {INPUT_FILE}...")
    print(f"   (This may take a minute for 1.31GB file)")

    # Read the large CSV
    df = pd.read_csv(INPUT_FILE)
    print(f"✅ Loaded {len(df):,} rows, {len(df.columns)} columns")
    print(f"   Memory usage: {df.memory_usage(deep=True).sum() / 1024**2:.1f} MB")

    # Create output directory
    OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

    # Strategy: Split by month and carrier to create ~500 files of 2-5MB each
    print(f"\n📊 Splitting by month and carrier...")

    if 'month' not in df.columns or 'op_unique_carrier' not in df.columns:
        print(f"   Available columns: {list(df.columns[:10])}...")
        print(f"   ⚠️  Warning: Expected 'month' and 'op_unique_carrier' columns")
        print(f"   Falling back to simple row-based splits...")

        # Fallback: split into chunks by row count
        chunk_size = len(df) // 500
        for i, start in enumerate(range(0, len(df), chunk_size)):
            chunk = df.iloc[start:start+chunk_size]
            output_file = OUTPUT_DIR / f"chunk_{i:04d}.csv"
            chunk.to_csv(output_file, index=False)
            if i % 50 == 0:
                print(f"   Created {i} files...")

        print(f"✅ Created {i+1} chunk files")
    else:
        # Split by month and carrier
        file_count = 0
        total_size = 0

        for month in sorted(df['month'].unique()):
            month_data = df[df['month'] == month]

            for carrier in sorted(month_data['op_unique_carrier'].unique()):
                carrier_data = month_data[month_data['op_unique_carrier'] == carrier]

                if len(carrier_data) == 0:
                    continue

                # Create filename
                filename = f"month_{month:02d}_carrier_{carrier}.csv"
                output_file = OUTPUT_DIR / filename

                # Save
                carrier_data.to_csv(output_file, index=False)

                file_size = output_file.stat().st_size
                total_size += file_size
                file_count += 1

                if file_count % 50 == 0:
                    print(f"   Created {file_count} files, {total_size / 1024**2:.1f} MB total...")

        print(f"\n✅ Split complete!")
        print(f"   Files created: {file_count}")
        print(f"   Total size: {total_size / 1024**2:.1f} MB")
        print(f"   Avg file size: {total_size / file_count / 1024:.1f} KB")
        print(f"   Output directory: {OUTPUT_DIR}")

    # Show some statistics
    files = list(OUTPUT_DIR.glob("*.csv"))
    if files:
        sizes = [f.stat().st_size for f in files[:100]]  # Sample first 100
        print(f"\n📈 File size distribution (sample):")
        print(f"   Min: {min(sizes) / 1024:.1f} KB")
        print(f"   Max: {max(sizes) / 1024:.1f} KB")
        print(f"   Avg: {sum(sizes) / len(sizes) / 1024:.1f} KB")

    print(f"\n🚀 Ready for benchmarking!")
    print(f"   These {file_count} files are perfect for testing concurrent I/O performance.")

if __name__ == "__main__":
    main()
