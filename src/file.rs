//! Async file operations using io_uring

use crate::error::{Error, Result};
use crate::worker::global_worker;
use std::fs::OpenOptions as StdOpenOptions;
use std::os::unix::io::{AsRawFd, RawFd};
use std::path::Path;
use std::{fs, io};

/// File open modes
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mode {
    Read,
    Write,
    ReadWrite,
    Append,
}

impl Mode {
    /// Parse mode string (e.g., "r", "w", "rb", "wb", "a", "r+")
    pub fn from_str(mode: &str) -> Result<Self> {
        // Remove 'b' suffix (binary mode is default in Rust)
        let mode = mode.trim_end_matches('b');

        match mode {
            "r" => Ok(Mode::Read),
            "w" => Ok(Mode::Write),
            "r+" | "w+" => Ok(Mode::ReadWrite),
            "a" => Ok(Mode::Append),
            _ => Err(Error::InvalidMode(mode.to_string())),
        }
    }

    /// Check if mode allows reading
    pub fn can_read(&self) -> bool {
        matches!(self, Mode::Read | Mode::ReadWrite)
    }

    /// Check if mode allows writing
    pub fn can_write(&self) -> bool {
        matches!(self, Mode::Write | Mode::ReadWrite | Mode::Append)
    }
}

/// Async file handle using io_uring
pub struct AsyncFile {
    fd: RawFd,
    mode: Mode,
    _file: fs::File, // Keep file alive to maintain fd
}

impl AsyncFile {
    /// Open from path string
    pub async fn open_path<P: AsRef<Path>>(path: P, mode: Mode) -> Result<Self> {
        let file = match mode {
            Mode::Read => fs::File::open(path.as_ref())?,
            Mode::Write => {
                StdOpenOptions::new()
                    .write(true)
                    .create(true)
                    .truncate(true)
                    .open(path.as_ref())?
            }
            Mode::ReadWrite => {
                StdOpenOptions::new()
                    .read(true)
                    .write(true)
                    .create(true)
                    .open(path.as_ref())?
            }
            Mode::Append => {
                StdOpenOptions::new()
                    .append(true)
                    .create(true)
                    .open(path.as_ref())?
            }
        };

        let fd = file.as_raw_fd();

        Ok(Self {
            fd,
            mode,
            _file: file,
        })
    }

    /// Read entire file contents
    pub async fn read_all(&mut self) -> Result<Vec<u8>> {
        self.check_readable()?;

        // Get file size
        let metadata = self._file.metadata()?;
        let size = metadata.len() as usize;

        if size == 0 {
            return Ok(Vec::new());
        }

        // Read entire file via worker thread
        let worker = global_worker();
        let buf = worker.read(self.fd, size, 0).await?;

        Ok(buf)
    }

    /// Read up to size bytes from the file
    pub async fn read(&mut self, size: Option<usize>) -> Result<Vec<u8>> {
        self.check_readable()?;

        // If no size specified, read entire file
        if size.is_none() {
            return self.read_all().await;
        }

        // Read specified size via worker thread
        let worker = global_worker();
        let buf = worker.read(self.fd, size.unwrap(), 0).await?;

        Ok(buf)
    }

    /// Write data to the file
    pub async fn write(&mut self, data: &[u8]) -> Result<usize> {
        self.check_writable()?;

        // Write via worker thread
        let worker = global_worker();
        let n = worker.write(self.fd, data.to_vec(), 0).await?;

        Ok(n)
    }

    /// Sync file to disk
    pub async fn flush(&mut self) -> Result<()> {
        self._file.sync_all()?;
        Ok(())
    }

    /// Close the file
    pub async fn close(&mut self) -> Result<()> {
        self._file.sync_all()?;
        Ok(())
    }

    /// Check if file is closed
    pub fn is_closed(&self) -> bool {
        false // File is open as long as Self exists
    }

    /// Check if mode allows reading
    fn check_readable(&self) -> Result<()> {
        if !self.mode.can_read() {
            return Err(Error::InvalidOperation(
                "File not opened for reading".to_string(),
            ));
        }
        Ok(())
    }

    /// Check if mode allows writing
    fn check_writable(&self) -> Result<()> {
        if !self.mode.can_write() {
            return Err(Error::InvalidOperation(
                "File not opened for writing".to_string(),
            ));
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_mode_parsing() {
        assert_eq!(Mode::from_str("r").unwrap(), Mode::Read);
        assert_eq!(Mode::from_str("rb").unwrap(), Mode::Read);
        assert_eq!(Mode::from_str("w").unwrap(), Mode::Write);
        assert_eq!(Mode::from_str("wb").unwrap(), Mode::Write);
        assert_eq!(Mode::from_str("r+").unwrap(), Mode::ReadWrite);
        assert_eq!(Mode::from_str("a").unwrap(), Mode::Append);

        assert!(Mode::from_str("xyz").is_err());
    }

    #[test]
    fn test_mode_capabilities() {
        assert!(Mode::Read.can_read());
        assert!(!Mode::Read.can_write());

        assert!(!Mode::Write.can_read());
        assert!(Mode::Write.can_write());

        assert!(Mode::ReadWrite.can_read());
        assert!(Mode::ReadWrite.can_write());

        assert!(!Mode::Append.can_read());
        assert!(Mode::Append.can_write());
    }
}
