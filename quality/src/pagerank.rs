use std::collections::HashMap;

/// Simulates the PageRank graph where nodes are page URLs and edges are links.
pub struct WebGraph {
    pub adjacency_list: HashMap<String, Vec<String>>,
}

impl WebGraph {
    pub fn new() -> Self {
        Self {
            adjacency_list: HashMap::new(),
        }
    }

    /// Adds a directed link from a source URL to a target URL.
    pub fn add_link(&mut self, source: &str, target: &str) {
        self.adjacency_list
            .entry(source.to_string())
            .or_insert_with(Vec::new)
            .push(target.to_string());
    }

    /// Computes a single iteration of PageRank.
    /// In production, this runs distributed over massive clusters (e.g., Pregel/Spark).
    pub fn compute_pagerank(&self, damping_factor: f64) -> HashMap<String, f64> {
        let num_pages = self.adjacency_list.len() as f64;
        let initial_rank = 1.0 / num_pages;
        let mut ranks: HashMap<String, f64> = self.adjacency_list.keys().map(|k| (k.clone(), initial_rank)).collect();
        
        let mut new_ranks: HashMap<String, f64> = HashMap::new();
        
        // Base rank given to all pages (handling random jumps)
        let base_rank = (1.0 - damping_factor) / num_pages;

        for (source, outlinks) in &self.adjacency_list {
            let num_outlinks = outlinks.len() as f64;
            let current_rank = ranks.get(source).unwrap_or(&0.0);
            
            let rank_to_distribute = current_rank / num_outlinks;
            
            for target in outlinks {
                *new_ranks.entry(target.clone()).or_insert(0.0) += rank_to_distribute;
            }
        }

        // Apply damping factor and base rank
        for rank in new_ranks.values_mut() {
            *rank = base_rank + damping_factor * *rank;
        }

        new_ranks
    }
}
