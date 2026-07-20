use std::collections::HashMap;

/// A node in the Knowledge Graph.
#[derive(Debug, PartialEq, Clone)]
pub struct KgNode {
    pub id: String,
    pub name: String,
    pub node_type: String,
}

/// A directed edge in the Knowledge Graph representing a relationship.
#[derive(Debug, PartialEq, Clone)]
pub struct KgEdge {
    pub source_id: String,
    pub target_id: String,
    pub relation: String,
}

/// An in-memory stub of a Knowledge Graph.
/// In production, this would interface with a Graph Database (e.g., Neo4j, Nebula Graph).
#[derive(Debug, Default)]
pub struct KnowledgeGraph {
    nodes: HashMap<String, KgNode>,
    edges: Vec<KgEdge>,
}

impl KnowledgeGraph {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn add_node(&mut self, node: KgNode) {
        self.nodes.insert(node.id.clone(), node);
    }

    pub fn add_edge(&mut self, edge: KgEdge) {
        self.edges.push(edge);
    }

    /// Links an extracted text string to a canonical Knowledge Graph Node ID, if it exists.
    pub fn link_entity(&self, text: &str) -> Option<&KgNode> {
        // Naive linking: O(N) search by exact name match.
        self.nodes.values().find(|n| n.name.eq_ignore_ascii_case(text))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_kg_linking() {
        let mut kg = KnowledgeGraph::new();
        kg.add_node(KgNode {
            id: "ORG_001".to_string(),
            name: "Google".to_string(),
            node_type: "Organization".to_string(),
        });

        assert!(kg.link_entity("Google").is_some());
        assert!(kg.link_entity("Yahoo").is_none());
    }
}
