//! Buffer management for efficient I/O operations
//!
//! Provides buffer pooling to minimize allocations in the hot path.

use bytes::{Bytes, BytesMut};
use std::sync::{Arc, Mutex};

/// Default buffer size for read operations (64 KB)
pub const DEFAULT_BUFFER_SIZE: usize = 64 * 1024;

/// Buffer pool for reusing allocations
pub struct BufferPool {
    pool: Arc<Mutex<Vec<BytesMut>>>,
    buffer_size: usize,
    max_pool_size: usize,
}

impl BufferPool {
    /// Create a new buffer pool
    pub fn new(buffer_size: usize, max_pool_size: usize) -> Self {
        Self {
            pool: Arc::new(Mutex::new(Vec::with_capacity(max_pool_size))),
            buffer_size,
            max_pool_size,
        }
    }

    /// Get a buffer from the pool or allocate a new one
    pub fn get(&self) -> BytesMut {
        let mut pool = self.pool.lock().unwrap();
        pool.pop().unwrap_or_else(|| BytesMut::with_capacity(self.buffer_size))
    }

    /// Return a buffer to the pool
    pub fn put(&self, mut buf: BytesMut) {
        let mut pool = self.pool.lock().unwrap();
        if pool.len() < self.max_pool_size {
            buf.clear();
            pool.push(buf);
        }
        // Otherwise drop the buffer
    }
}

impl Default for BufferPool {
    fn default() -> Self {
        Self::new(DEFAULT_BUFFER_SIZE, 32)
    }
}

/// Allocate a buffer with the specified size
pub fn allocate_buffer(size: usize) -> BytesMut {
    BytesMut::with_capacity(size)
}

/// Convert BytesMut to Bytes (zero-copy freeze)
pub fn freeze_buffer(buf: BytesMut) -> Bytes {
    buf.freeze()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_buffer_pool() {
        let pool = BufferPool::new(1024, 2);

        // Get buffer
        let buf1 = pool.get();
        assert_eq!(buf1.capacity(), 1024);

        // Return it
        pool.put(buf1);

        // Get it back (should be reused)
        let buf2 = pool.get();
        assert_eq!(buf2.capacity(), 1024);
    }

    #[test]
    fn test_buffer_pool_max_size() {
        let pool = BufferPool::new(1024, 2);

        // Fill the pool
        let buf1 = pool.get();
        let buf2 = pool.get();
        let buf3 = pool.get();

        pool.put(buf1);
        pool.put(buf2);
        pool.put(buf3); // This should be dropped

        // Pool should have only 2 buffers
        assert_eq!(pool.pool.lock().unwrap().len(), 2);
    }
}
