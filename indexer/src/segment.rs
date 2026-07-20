use crate::inverted_index::InvertedIndex;
use crate::vector_index::HnswIndex;
use serde::{Deserialize, Serialize};
use std::path::Path;
use anyhow::{Context, Result};
use std::fs::File;
use std::io::{BufReader, BufWriter};

/// A Segment represents a self-contained chunk of the index.
#[derive(Debug, Default, Serialize, Deserialize)]
pub struct Segment {
    pub id: u64,
    pub inverted_index: InvertedIndex,
    pub vector_index: HnswIndex,
}

impl Segment {
    pub fn new(id: u64) -> Self {
        Self {
            id,
            inverted_index: InvertedIndex::default(),
            vector_index: HnswIndex::default(),
        }
    }

    /// Serializes and saves the segment to disk using bincode.
    pub fn save_to_disk(&self, path: &Path) -> Result<()> {
        let file = File::create(path).with_context(|| format!("Failed to create file: {:?}", path))?;
        let writer = BufWriter::new(file);
        bincode::serialize_into(writer, &self).context("Failed to serialize segment to bincode")?;
        Ok(())
    }

    /// Loads and deserializes a segment from disk.
    pub fn load_from_disk(path: &Path) -> Result<Self> {
        let file = File::open(path).with_context(|| format!("Failed to open file: {:?}", path))?;
        let reader = BufReader::new(file);
        let segment = bincode::deserialize_from(reader).context("Failed to deserialize segment")?;
        Ok(segment)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::inverted_index::Posting;

    #[test]
    fn test_segment_serialization() {
        let mut segment = Segment::new(1);
        segment.inverted_index.term_dict.insert("test".to_string(), 0);
        segment.inverted_index.postings.insert(0, vec![Posting { doc_id: 10, frequency: 5 }]);
        segment.vector_index.add_vector(10, vec![1.0, 2.0, 3.0]);

        let path = std::env::temp_dir().join("test_segment_hnsw.bin");
        segment.save_to_disk(&path).expect("Failed to save segment");

        let loaded = Segment::load_from_disk(&path).expect("Failed to load segment");
        assert_eq!(loaded.id, 1);
        assert_eq!(loaded.inverted_index.term_dict.get("test"), Some(&0));
        assert_eq!(loaded.inverted_index.postings[&0][0].frequency, 5);
        
        let results = loaded.vector_index.search(&[1.0, 2.0, 3.0], 1);
        assert_eq!(results[0].0, 10);
        
        let _ = std::fs::remove_file(&path);
    }
}
