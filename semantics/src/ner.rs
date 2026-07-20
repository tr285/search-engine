/// Represents an extracted Named Entity.
#[derive(Debug, PartialEq, Clone)]
pub struct Entity {
    pub text: String,
    pub entity_type: EntityType,
    pub start_pos: usize,
    pub end_pos: usize,
}

#[derive(Debug, PartialEq, Clone)]
pub enum EntityType {
    Person,
    Location,
    Organization,
    Product,
    Date,
    Other,
}

/// Trait for extracting entities from plain text.
pub trait EntityExtractor {
    fn extract(&self, text: &str) -> Vec<Entity>;
}

/// A naive rule-based stub for Entity Extraction.
/// In production, this would use a machine learning model (e.g., BERT-based NER).
pub struct StubEntityExtractor;

impl EntityExtractor for StubEntityExtractor {
    fn extract(&self, text: &str) -> Vec<Entity> {
        let mut entities = Vec::new();
        
        // Naive mock extraction: looking for capitalized words as "Person"
        // This is strictly a placeholder.
        if text.contains("Alice") {
            entities.push(Entity {
                text: "Alice".to_string(),
                entity_type: EntityType::Person,
                start_pos: text.find("Alice").unwrap(),
                end_pos: text.find("Alice").unwrap() + 5,
            });
        }
        
        if text.contains("Google") {
            entities.push(Entity {
                text: "Google".to_string(),
                entity_type: EntityType::Organization,
                start_pos: text.find("Google").unwrap(),
                end_pos: text.find("Google").unwrap() + 6,
            });
        }

        entities
    }
}
