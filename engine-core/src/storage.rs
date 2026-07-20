use std::fs::File;
use std::io::{self, Write};
use std::path::Path;
use memmap2::Mmap;
use lz4_flex::{compress_prepend_size, decompress_size_prepended};
// Removed unused imports
use crate::schema::Document;
use crate::index::DocId;
use thiserror::Error;

#[derive(Error, Debug)]
pub enum StorageError {
    #[error("IO Error: {0}")]
    Io(#[from] io::Error),
    #[error("Serialization Error: {0}")]
    Serialization(#[from] bincode::Error),
    #[error("Compression Error: {0}")]
    Compression(String),
}

/// A writer for creating the forward index (document store).
/// Documents are serialized, compressed with LZ4, and appended to a file.
pub struct SegmentWriter {
    file: File,
    offsets: Vec<u64>,
    current_offset: u64,
}

impl SegmentWriter {
    pub fn create<P: AsRef<Path>>(path: P) -> Result<Self, StorageError> {
        let file = File::create(path)?;
        Ok(Self {
            file,
            offsets: Vec::new(),
            current_offset: 0,
        })
    }

    pub fn add_document(&mut self, doc: &Document) -> Result<DocId, StorageError> {
        let serialized = bincode::serialize(doc)?;
        let compressed = compress_prepend_size(&serialized);
        
        self.file.write_all(&compressed)?;
        
        let doc_id = self.offsets.len() as DocId;
        self.offsets.push(self.current_offset);
        self.current_offset += compressed.len() as u64;
        
        Ok(doc_id)
    }

    pub fn finish(mut self) -> Result<Vec<u64>, StorageError> {
        self.file.flush()?;
        Ok(self.offsets)
    }
}

/// A reader for the forward index utilizing memory-mapped files for zero-copy IO.
pub struct SegmentReader {
    mmap: Mmap,
    offsets: Vec<u64>,
}

impl SegmentReader {
    pub fn open<P: AsRef<Path>>(path: P, offsets: Vec<u64>) -> Result<Self, StorageError> {
        let file = File::open(path)?;
        let mmap = unsafe { Mmap::map(&file)? };
        Ok(Self { mmap, offsets })
    }

    pub fn get_document(&self, doc_id: DocId) -> Result<Option<Document>, StorageError> {
        if (doc_id as usize) >= self.offsets.len() {
            return Ok(None);
        }
        
        let start = self.offsets[doc_id as usize] as usize;
        let end = if (doc_id as usize) + 1 < self.offsets.len() {
            self.offsets[(doc_id as usize) + 1] as usize
        } else {
            self.mmap.len()
        };

        let compressed_data = &self.mmap[start..end];
        let decompressed = decompress_size_prepended(compressed_data)
            .map_err(|e| StorageError::Compression(e.to_string()))?;
            
        let doc: Document = bincode::deserialize(&decompressed)?;
        Ok(Some(doc))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::schema::{Document, FieldId, Value};
    use tempfile::NamedTempFile;

    #[test]
    fn test_storage_read_write() {
        let temp_file = NamedTempFile::new().unwrap();
        let path = temp_file.path().to_owned();

        let mut doc = Document::new();
        doc.add_value(FieldId(0), Value::Text("Secure and Reliable".to_string()));

        // Write
        let offsets = {
            let mut writer = SegmentWriter::create(&path).unwrap();
            let doc_id = writer.add_document(&doc).unwrap();
            assert_eq!(doc_id, 0);
            writer.finish().unwrap()
        };

        // Read
        let reader = SegmentReader::open(&path, offsets).unwrap();
        let retrieved = reader.get_document(0).unwrap().unwrap();
        
        assert_eq!(
            retrieved.get_values(FieldId(0)).unwrap()[0],
            Value::Text("Secure and Reliable".to_string())
        );
    }
}
