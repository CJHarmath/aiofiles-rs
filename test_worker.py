#!/usr/bin/env python3
"""Quick test of worker thread implementation"""

import asyncio
import aiofiles_rs

async def test_basic_read():
    """Test basic read operation"""
    print("Testing basic read...")
    async with await aiofiles_rs.open("Cargo.toml", "r") as f:
        data = await f.read()
        print(f"✓ Read {len(data)} bytes from Cargo.toml")
        assert len(data) > 0

async def test_concurrent_reads():
    """Test concurrent read operations"""
    print("\nTesting concurrent reads...")

    async def read_file(path):
        async with await aiofiles_rs.open(path, "r") as f:
            return await f.read()

    # Read multiple files concurrently
    results = await asyncio.gather(
        read_file("Cargo.toml"),
        read_file("pyproject.toml"),
        read_file("README.md"),
        read_file("Cargo.toml"),  # Read same file again
        read_file("pyproject.toml"),  # And again
    )

    print(f"✓ Successfully read {len(results)} files concurrently")
    for i, data in enumerate(results):
        print(f"  File {i+1}: {len(data)} bytes")

async def test_write():
    """Test write operation"""
    print("\nTesting write...")
    test_file = "/tmp/aiofiles_rs_test.txt"
    test_data = b"Hello from io_uring worker thread!\n" * 100

    async with await aiofiles_rs.open(test_file, "w") as f:
        n = await f.write(test_data)
        print(f"✓ Wrote {n} bytes")

    # Verify
    async with await aiofiles_rs.open(test_file, "r") as f:
        data = await f.read()
        print(f"✓ Read back {len(data)} bytes")
        assert data == test_data

async def main():
    print("=" * 60)
    print("Testing aiofiles-rs with io_uring worker thread")
    print("=" * 60)

    try:
        await test_basic_read()
        await test_concurrent_reads()
        await test_write()

        print("\n" + "=" * 60)
        print("✅ All tests passed!")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        raise

if __name__ == "__main__":
    asyncio.run(main())
