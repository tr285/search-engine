use serde::{Deserialize, Serialize};
use std::collections::HashMap;

/// Type alias for Document IDs.
pub type DocId = u64;
/// Type alias for Term IDs.
pub type TermId = u32;

/// A posting entry contains a document ID and the frequency of the term in that document.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Posting {
    pub doc_id: DocId,
    pub frequency: u32,
}

/// The Inverted Index maps terms to posting lists.
#[derive(Debug, Default, Serialize, Deserialize)]
pub struct InvertedIndex {
    /// Term Dictionary mapping a term (string) to a Term ID.
    pub term_dict: HashMap<String, TermId>,
    /// Posting Lists mapping a Term ID to a list of Postings.
    pub postings: HashMap<TermId, Vec<Posting>>,
    /// Counter to generate new Term IDs.
    pub next_term_id: TermId,
}

impl InvertedIndex {
    pub fn new() -> Self {
        Self::default()
    }

    /// Adds a term occurrence for a specific document to the index.
    pub fn add_term(&mut self, term: &str, doc_id: DocId) {
        let term_id = *self.term_dict.entry(term.to_string()).or_insert_with(|| {
            let id = self.next_term_id;
            self.next_term_id += 1;
            id
        });

        let posting_list = self.postings.entry(term_id).or_insert_with(Vec::new);

        if let Some(posting) = posting_list.last_mut() {
            if posting.doc_id == doc_id {
                posting.frequency += 1;
                return;
            }
        }
        
        posting_list.push(Posting {
            doc_id,
            frequency: 1,
        });
    }

    /// Retrieves the posting list for a given term.
    pub fn get_postings(&self, term: &str) -> Option<&[Posting]> {
        self.term_dict
            .get(term)
            .and_then(|term_id| self.postings.get(term_id))
            .map(|list| list.as_slice())
    }
}
