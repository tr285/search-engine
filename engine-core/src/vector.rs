use serde::{Serialize, Deserialize};
use rand::Rng;
use std::collections::{BinaryHeap, HashSet};
use std::cmp::Ordering;

/// SIMD-optimized distance calculations (stubs for this deep-dive)
pub mod distance {
    #[inline(always)]
    pub fn euclidean_distance(a: &[f32], b: &[f32]) -> f32 {
        a.iter().zip(b.iter())
            .map(|(x, y)| (x - y) * (x - y))
            .sum::<f32>()
            .sqrt()
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum DistanceMetric {
    Euclidean,
}

/// A node in the HNSW graph.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HnswNode {
    pub doc_id: u32,
    pub vector: Vec<f32>,
    /// Connections at different layers. `connections[0]` is the base layer.
    pub connections: Vec<Vec<usize>>, 
}

/// Foundation for Hierarchical Navigable Small World (HNSW) graph for Approximate Nearest Neighbors (ANN)
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HnswIndex {
    pub nodes: Vec<HnswNode>,
    pub metric: DistanceMetric,
    pub entry_point: Option<usize>,
    pub max_level: usize,
    // Hyperparameters
    pub m: usize,
    pub m_max: usize,
    pub m_max0: usize,
    pub ef_construction: usize,
    pub level_mult: f64,
}

impl Default for HnswIndex {
    fn default() -> Self {
        Self::new(DistanceMetric::Euclidean, 16, 200)
    }
}

// Helper struct for BinaryHeap (min-heap/max-heap behavior for distances)
#[derive(Debug, Clone, PartialEq)]
struct NodeDist {
    node_idx: usize,
    dist: f32,
}
impl Eq for NodeDist {}
impl PartialOrd for NodeDist {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        // Reverse order so BinaryHeap acts as a min-heap based on distance
        other.dist.partial_cmp(&self.dist)
    }
}
impl Ord for NodeDist {
    fn cmp(&self, other: &Self) -> Ordering {
        self.partial_cmp(other).unwrap_or(Ordering::Equal)
    }
}

impl HnswIndex {
    pub fn new(metric: DistanceMetric, m: usize, ef_construction: usize) -> Self {
        let level_mult = 1.0 / (m as f64).ln();
        Self {
            nodes: Vec::new(),
            metric,
            entry_point: None,
            max_level: 0,
            m,
            m_max: m,
            m_max0: m * 2,
            ef_construction,
            level_mult,
        }
    }

    fn distance(&self, a: &[f32], b: &[f32]) -> f32 {
        distance::euclidean_distance(a, b) // Simplify to Euclidean for this deep-dive
    }

    /// Adds a vector to the HNSW index.
    pub fn add_vector(&mut self, doc_id: u32, vector: Vec<f32>) {
        let new_node_idx = self.nodes.len();
        
        let mut rng = rand::thread_rng();
        // Stochastic level generation
        let level = (-rng.gen::<f64>().ln() * self.level_mult).floor() as usize;
        
        let mut new_node = HnswNode {
            doc_id,
            vector: vector.clone(),
            connections: vec![Vec::new(); level + 1],
        };

        if self.entry_point.is_none() {
            self.entry_point = Some(new_node_idx);
            self.max_level = level;
            self.nodes.push(new_node);
            return;
        }

        let mut ep = self.entry_point.unwrap();
        let mut current_max_level = self.max_level;

        // 1. Search from the top layer down to the insertion layer
        for l in (level + 1..=current_max_level).rev() {
            ep = self.search_layer(&vector, ep, 1, l)[0];
        }

        self.nodes.push(new_node);

        // 2. Search and connect at insertion layer and below
        let max_l = std::cmp::min(level, current_max_level);
        for l in (0..=max_l).rev() {
            let mut neighbors = self.search_layer(&vector, ep, self.ef_construction, l);
            // Select M neighbors
            let m_max = if l == 0 { self.m_max0 } else { self.m_max };
            neighbors.truncate(m_max);
            
            // Add bidirectional connections
            for n_idx in &neighbors {
                self.nodes[new_node_idx].connections[l].push(*n_idx);
                // Connect back
                self.nodes[*n_idx].connections[l].push(new_node_idx);
                
                // Prune if exceeded m_max
                if self.nodes[*n_idx].connections[l].len() > m_max {
                    // Simple pruning: just remove the furthest (we should re-sort in reality)
                    self.nodes[*n_idx].connections[l].pop();
                }
            }
            ep = neighbors[0];
        }

        if level > self.max_level {
            self.max_level = level;
            self.entry_point = Some(new_node_idx);
        }
    }

    /// Greedily searches a specific layer starting from an entry point.
    fn search_layer(&self, query: &[f32], ep: usize, ef: usize, layer: usize) -> Vec<usize> {
        let mut visited = HashSet::new();
        visited.insert(ep);
        
        let mut candidates = BinaryHeap::new(); // Min-heap
        let mut results = BinaryHeap::new();    // Min-heap (simulating Max-heap for Furthest)
        
        let dist = self.distance(&self.nodes[ep].vector, query);
        candidates.push(NodeDist { node_idx: ep, dist });
        results.push(NodeDist { node_idx: ep, dist });

        while let Some(c) = candidates.pop() {
            // Because results is a min-heap but we want to prune the FURTHEST,
            // we have to iterate to find the max distance. 
            // In a real implementation, we'd use a dual heap or BTreeSet.
            let furthest_res_dist = results.iter().map(|n| n.dist).fold(0.0_f32, f32::max);
            
            if c.dist > furthest_res_dist {
                break;
            }

            for &neighbor in &self.nodes[c.node_idx].connections[layer] {
                if !visited.contains(&neighbor) {
                    visited.insert(neighbor);
                    let n_dist = self.distance(&self.nodes[neighbor].vector, query);
                    
                    let furthest_res_dist = results.iter().map(|n| n.dist).fold(0.0_f32, f32::max);
                    if results.len() < ef || n_dist < furthest_res_dist {
                        candidates.push(NodeDist { node_idx: neighbor, dist: n_dist });
                        results.push(NodeDist { node_idx: neighbor, dist: n_dist });
                        
                        if results.len() > ef {
                            // Find and remove max (slow in BinaryHeap, but works for stub)
                            let mut vec = results.into_vec();
                            vec.sort_by(|a, b| a.dist.partial_cmp(&b.dist).unwrap());
                            vec.pop(); // remove max
                            results = BinaryHeap::from(vec);
                        }
                    }
                }
            }
        }

        let mut final_results: Vec<_> = results.into_iter().collect();
        final_results.sort_by(|a, b| a.dist.partial_cmp(&b.dist).unwrap()); // closest first
        final_results.into_iter().map(|n| n.node_idx).collect()
    }

    /// External API to search for the nearest K neighbors.
    pub fn search(&self, query: &[f32], k: usize) -> Vec<(u32, f32)> {
        if self.entry_point.is_none() {
            return vec![];
        }

        let mut ep = self.entry_point.unwrap();
        // Route down to layer 0
        for l in (1..=self.max_level).rev() {
            let res = self.search_layer(query, ep, 1, l);
            if !res.is_empty() {
                ep = res[0];
            }
        }

        // Search in layer 0 with ef = max(k, ef_construction)
        let ef = std::cmp::max(k, self.ef_construction);
        let nearest = self.search_layer(query, ep, ef, 0);
        
        nearest.into_iter()
            .take(k)
            .map(|idx| (self.nodes[idx].doc_id, self.distance(&self.nodes[idx].vector, query)))
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_hnsw_insertion_and_search() {
        let mut index = HnswIndex::new(DistanceMetric::Euclidean, 4, 10);
        
        // Insert some vectors
        index.add_vector(1, vec![1.0, 0.0]);
        index.add_vector(2, vec![0.0, 1.0]);
        index.add_vector(3, vec![0.5, 0.5]);
        index.add_vector(4, vec![10.0, 10.0]);

        // Search for vector closest to [1.0, 0.0]
        let results = index.search(&[0.9, 0.1], 2);
        
        assert_eq!(results.len(), 2);
        assert_eq!(results[0].0, 1); // Doc 1 should be closest
    }
}
