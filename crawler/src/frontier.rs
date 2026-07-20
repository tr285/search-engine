use std::collections::{HashSet, VecDeque};

/// URL Frontier is responsible for managing the queue of URLs to be crawled.
#[derive(Debug, Default)]
pub struct UrlFrontier {
    queue: VecDeque<String>,
    visited: HashSet<String>,
}

impl UrlFrontier {
    pub fn new() -> Self {
        Self::default()
    }

    /// Enqueues a URL to be visited, if it hasn't been visited or queued already.
    pub fn enqueue(&mut self, url: String) {
        if !self.visited.contains(&url) {
            // Mark as visited as soon as it's enqueued to prevent duplicate enqueues
            self.visited.insert(url.clone());
            self.queue.push_back(url);
        }
    }

    /// Dequeues the next URL to visit.
    pub fn dequeue(&mut self) -> Option<String> {
        self.queue.pop_front()
    }

    /// Returns the number of URLs currently in the queue.
    pub fn size(&self) -> usize {
        self.queue.len()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_frontier_enqueue_dequeue() {
        let mut frontier = UrlFrontier::new();
        frontier.enqueue("https://example.com".to_string());
        frontier.enqueue("https://google.com".to_string());
        
        // Duplicate shouldn't be added
        frontier.enqueue("https://example.com".to_string());
        
        assert_eq!(frontier.size(), 2);
        
        assert_eq!(frontier.dequeue(), Some("https://example.com".to_string()));
        assert_eq!(frontier.dequeue(), Some("https://google.com".to_string()));
        assert_eq!(frontier.dequeue(), None);
    }
}
