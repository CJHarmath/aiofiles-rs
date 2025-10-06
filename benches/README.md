# aiofiles-rs Benchmarks

This directory contains performance benchmarks demonstrating the speed advantages of `aiofiles-rs` over traditional async file I/O approaches.

## Setup

### 1. Install Dependencies

```bash
uv add --dev pandas polars matplotlib plotly aiofiles faker
```

### 2. Download Benchmark Data

Download the Kaggle 2024 Flight Delay dataset:

1. Go to https://www.kaggle.com/datasets/hrishitpatil/flight-data-2024
2. Download `flight_data_2024.csv` (1.31GB)
3. Place it in `benches/data/flight_data_2024.csv`

Or use the Kaggle API:

```bash
# Install kaggle CLI
pip install kaggle

# Configure API credentials (get from https://www.kaggle.com/settings)
export KAGGLE_USERNAME=your_username
export KAGGLE_KEY=your_api_key

# Download dataset
cd benches/data
kaggle datasets download -d hrishitpatil/flight-data-2024
unzip flight-data-2024.zip
```

### 3. Prepare Benchmark Data

```bash
# Split large CSV into many small files for concurrent testing
python benches/prepare_data.py

# Generate controlled test data
python benches/generate_test_data.py
```

This will create:
- `benches/data/flight_splits/` - 500 CSV files (~2-3MB each) split by month/carrier
- `benches/data/synthetic/` - 1000 small synthetic CSV files for controlled tests

## Running Benchmarks

### Compare All Approaches

```bash
# Run comprehensive benchmark suite
python benches/compare.py
```

This compares three approaches:
1. **Synchronous I/O** - Baseline using `open()` / `read()` / `write()`
2. **aiofiles** - Async with ThreadPoolExecutor
3. **aiofiles-rs** - True async with io_uring

### Individual Benchmarks

```bash
# Many small files (io_uring sweet spot)
python benches/many_small_files.py

# Large file streaming
python benches/large_file_streaming.py

# FastAPI server load test
python benches/fastapi_flight_api.py

# Mixed read/write workload
python benches/mixed_workload.py
```

## Benchmark Scenarios

### 1. Many Small Files (`many_small_files.py`)
- **Goal**: Show io_uring advantage for concurrent I/O
- **Test**: Read 100/500/1000 small CSVs (1-10MB) concurrently
- **Metrics**: Throughput (MB/s), p50/p95/p99 latency, CPU usage
- **Expected**: 2-3x improvement over aiofiles

### 2. Large File Streaming (`large_file_streaming.py`)
- **Goal**: Memory-efficient processing of large datasets
- **Test**: Stream and process 1.31GB flight data
- **Metrics**: Peak memory, processing time
- **Expected**: Lower memory usage, 1.5-2x faster

### 3. FastAPI Server (`fastapi_flight_api.py`)
- **Goal**: Real-world web application performance
- **Test**: API serving flight data under 100+ concurrent requests
- **Metrics**: Requests/sec, p99 latency, CPU%
- **Expected**: 2-3x more throughput, lower CPU

### 4. Mixed Workload (`mixed_workload.py`)
- **Goal**: Realistic simultaneous read/write operations
- **Test**: Concurrent reads + writes (file uploads scenario)
- **Metrics**: Total throughput, latency
- **Expected**: Better scaling under mixed load

## Results

After running benchmarks, results are saved to:
- `benches/results/` - Raw timing data (CSV/JSON)
- `benches/results/graphs/` - Performance comparison graphs
- `benches/results/report.md` - Summary with tables and graphs

The report can be directly included in the main README.

## Hardware Notes

Benchmarks are sensitive to:
- **Disk type**: NVMe SSD recommended for io_uring benefits
- **Kernel version**: 5.10+ recommended
- **CPU cores**: More cores = better for threadpool comparison

Include hardware specs when sharing results:
```bash
# Add to benchmark output
uname -r  # Kernel version
lsblk     # Disk type
lscpu     # CPU info
```
