//! Error handling and conversion to Python exceptions

use pyo3::exceptions::{PyIOError, PyOSError, PyValueError};
use pyo3::PyErr;
use std::io;

/// Result type alias for our operations
pub type Result<T> = std::result::Result<T, Error>;

/// Error types for file operations
#[derive(Debug)]
pub enum Error {
    /// I/O error from file operations
    Io(io::Error),
    /// Invalid mode string
    InvalidMode(String),
    /// File not open
    FileClosed,
    /// Invalid operation for current mode
    InvalidOperation(String),
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Error::Io(e) => write!(f, "I/O error: {}", e),
            Error::InvalidMode(mode) => write!(f, "Invalid file mode: {}", mode),
            Error::FileClosed => write!(f, "I/O operation on closed file"),
            Error::InvalidOperation(msg) => write!(f, "Invalid operation: {}", msg),
        }
    }
}

impl std::error::Error for Error {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Error::Io(e) => Some(e),
            _ => None,
        }
    }
}

impl From<io::Error> for Error {
    fn from(e: io::Error) -> Self {
        Error::Io(e)
    }
}

impl From<Error> for PyErr {
    fn from(e: Error) -> Self {
        match e {
            Error::Io(io_err) => PyIOError::new_err(io_err.to_string()),
            Error::InvalidMode(mode) => PyValueError::new_err(format!("Invalid mode: {}", mode)),
            Error::FileClosed => PyValueError::new_err("I/O operation on closed file"),
            Error::InvalidOperation(msg) => PyOSError::new_err(msg),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_error_display() {
        let err = Error::InvalidMode("xyz".to_string());
        assert_eq!(err.to_string(), "Invalid file mode: xyz");

        let err = Error::FileClosed;
        assert_eq!(err.to_string(), "I/O operation on closed file");
    }

    #[test]
    fn test_io_error_conversion() {
        let io_err = io::Error::new(io::ErrorKind::NotFound, "file not found");
        let err: Error = io_err.into();
        assert!(matches!(err, Error::Io(_)));
    }
}
