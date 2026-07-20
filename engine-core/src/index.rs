use std::collections::{HashMap, BTreeMap};
use roaring::RoaringBitmap;
use serde::{Serialize, Deserialize};
use crate::schema::FieldId;

/// A local document ID within a segment.
pub type DocId = u32;

/// Postings list, representing a set of document IDs that contain a specific term.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct PostingsList {
    /// SIMD-optimized compressed bitmap of document IDs
    doc_ids: RoaringBitmap,
    // Future: frequencies, positions for phrase queries and BM25 scoring
    // frequencies: Vec<u32>,
}

impl PostingsList {
    pub fn new() -> Self {
        Self {
            doc_ids: RoaringBitmap::new(),
        }
    }

    pub fn add_doc(&mut self, doc_id: DocId) {
        self.doc_ids.insert(doc_id);
    }

    pub fn get_doc_ids(&self) -> &RoaringBitmap {
        &self.doc_ids
    }
}

/// Simple in-memory term dictionary.
/// In a production system, this would be an FST (Finite State Transducer) or a Trie 
/// to save memory, and likely memory-mapped.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Dictionary {
    // Mapping from term string to a postings list
    terms: BTreeMap<String, PostingsList>,
}

impl Dictionary {
    pub fn new() -> Self {
        Self {
            terms: BTreeMap::new(),
        }
    }

    pub fn add_term(&mut self, term: &str, doc_id: DocId) {
        self.terms.entry(term.to_string())
            .or_insert_with(PostingsList::new)
            .add_doc(doc_id);
    }

    pub fn get_postings(&self, term: &str) -> Option<&PostingsList> {
        self.terms.get(term)
    }
}

/// The overall Inverted Index for a segment, containing dictionaries for all indexed fields.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct InvertedIndex {
    fields: HashMap<FieldId, Dictionary>,
}

impl InvertedIndex {
    pub fn new() -> Self {
        Self {
            fields: HashMap::new(),
        }
    }

    pub fn add_term(&mut self, field: FieldId, term: &str, doc_id: DocId) {
        self.fields.entry(field)
            .or_insert_with(Dictionary::new)
            .add_term(term, doc_id);
    }

    pub fn get_postings(&self, field: FieldId, term: &str) -> Option<&PostingsList> {
        self.fields.get(&field)?.get_postings(term)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_inverted_index() {
        let mut index = InvertedIndex::new();
        let title_field = FieldId(0);
        let body_field = FieldId(1);

        // Doc 1
        index.add_term(title_field, "hello", 1);
        index.add_term(title_field, "world", 1);

        // Doc 2
        index.add_term(title_field, "hello", 2);
        index.add_term(body_field, "world", 2);

        let hello_postings = index.get_postings(title_field, "hello").unwrap();
        assert!(hello_postings.get_doc_ids().contains(1));
        assert!(hello_postings.get_doc_ids().contains(2));

        let world_postings_title = index.get_postings(title_field, "world").unwrap();
        assert!(world_postings_title.get_doc_ids().contains(1));
        assert!(!world_postings_title.get_doc_ids().contains(2));

        let world_postings_body = index.get_postings(body_field, "world").unwrap();
        assert!(world_postings_body.get_doc_ids().contains(2));
        assert!(!world_postings_body.get_doc_ids().contains(1));
    }
}
