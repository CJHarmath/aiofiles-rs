#!/usr/bin/env python3
"""
Generate synthetic CSV files for controlled benchmarking.

Creates 1000 small CSV files with realistic data using Faker.
This provides controlled test data to complement the real Kaggle dataset.
"""

from faker import Faker
import csv
from pathlib import Path
import random

DATA_DIR = Path(__file__).parent / "data" / "synthetic"
FAKER_SEED = 42  # Reproducible data

def generate_sensor_data(fake, num_rows):
    """Generate sensor reading data (IoT/monitoring scenario)."""
    data = []
    for _ in range(num_rows):
        data.append({
            'timestamp': fake.date_time_this_year().isoformat(),
            'sensor_id': f"SENSOR_{random.randint(1000, 9999)}",
            'temperature': round(random.uniform(15.0, 35.0), 2),
            'humidity': round(random.uniform(30.0, 80.0), 2),
            'pressure': round(random.uniform(980.0, 1040.0), 2),
            'location': fake.city(),
            'status': random.choice(['OK', 'OK', 'OK', 'WARNING', 'ERROR'])
        })
    return data

def generate_transaction_logs(fake, num_rows):
    """Generate transaction logs (financial/e-commerce scenario)."""
    data = []
    for _ in range(num_rows):
        data.append({
            'transaction_id': fake.uuid4(),
            'timestamp': fake.date_time_this_year().isoformat(),
            'user_id': f"USR_{random.randint(10000, 99999)}",
            'amount': round(random.uniform(1.0, 1000.0), 2),
            'currency': random.choice(['USD', 'EUR', 'GBP', 'JPY']),
            'status': random.choice(['completed', 'completed', 'pending', 'failed']),
            'merchant': fake.company(),
            'category': random.choice(['food', 'retail', 'entertainment', 'transport'])
        })
    return data

def generate_api_logs(fake, num_rows):
    """Generate API request logs (web service scenario)."""
    data = []
    endpoints = ['/api/users', '/api/products', '/api/orders', '/api/auth', '/api/search']
    methods = ['GET', 'POST', 'PUT', 'DELETE']

    for _ in range(num_rows):
        data.append({
            'timestamp': fake.date_time_this_year().isoformat(),
            'request_id': fake.uuid4(),
            'method': random.choice(methods),
            'endpoint': random.choice(endpoints),
            'status_code': random.choice([200, 200, 200, 201, 400, 404, 500]),
            'response_time_ms': random.randint(10, 2000),
            'ip_address': fake.ipv4(),
            'user_agent': fake.user_agent()
        })
    return data

def save_csv(data, filepath):
    """Save data to CSV file."""
    if not data:
        return

    with open(filepath, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)

def main():
    fake = Faker()
    Faker.seed(FAKER_SEED)
    random.seed(FAKER_SEED)

    DATA_DIR.mkdir(exist_ok=True, parents=True)

    print(f"🎲 Generating synthetic test data...")
    print(f"   Output directory: {DATA_DIR}")

    # Generate mix of file sizes for different test scenarios
    # Small: 100-500 rows (~5-25 KB)
    # Medium: 500-2000 rows (~25-100 KB)
    # Large: 2000-10000 rows (~100-500 KB)

    file_configs = [
        # 700 small files (most common case)
        ('small', 100, 500, 700),
        # 250 medium files
        ('medium', 500, 2000, 250),
        # 50 large files
        ('large', 2000, 10000, 50),
    ]

    generators = [
        ('sensor', generate_sensor_data),
        ('transaction', generate_transaction_logs),
        ('api_log', generate_api_logs),
    ]

    file_count = 0
    total_size = 0

    for size_category, min_rows, max_rows, count in file_configs:
        print(f"\n📝 Generating {count} {size_category} files ({min_rows}-{max_rows} rows)...")

        for i in range(count):
            # Rotate through different data types
            data_type, generator_func = generators[file_count % len(generators)]

            num_rows = random.randint(min_rows, max_rows)
            data = generator_func(fake, num_rows)

            filename = f"{data_type}_{size_category}_{i:04d}.csv"
            filepath = DATA_DIR / filename

            save_csv(data, filepath)

            file_size = filepath.stat().st_size
            total_size += file_size
            file_count += 1

            if file_count % 100 == 0:
                print(f"   Created {file_count} files, {total_size / 1024**2:.1f} MB total...")

    print(f"\n✅ Generation complete!")
    print(f"   Files created: {file_count}")
    print(f"   Total size: {total_size / 1024**2:.1f} MB")
    print(f"   Avg file size: {total_size / file_count / 1024:.1f} KB")

    # Show distribution
    files = list(DATA_DIR.glob("*.csv"))
    sizes = [f.stat().st_size for f in files]

    print(f"\n📊 File size distribution:")
    print(f"   Min: {min(sizes) / 1024:.1f} KB")
    print(f"   Max: {max(sizes) / 1024:.1f} KB")
    print(f"   Median: {sorted(sizes)[len(sizes)//2] / 1024:.1f} KB")
    print(f"   Total: {sum(sizes) / 1024**2:.1f} MB")

    # Show file type breakdown
    print(f"\n📂 File types:")
    for data_type, _ in generators:
        type_count = len(list(DATA_DIR.glob(f"{data_type}_*.csv")))
        print(f"   {data_type}: {type_count} files")

    print(f"\n🚀 Synthetic data ready for benchmarking!")
    print(f"   Perfect for controlled tests with known characteristics.")

if __name__ == "__main__":
    main()
