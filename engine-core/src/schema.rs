use std::collections::HashMap;
use std::sync::Arc;
use serde::{Serialize, Deserialize};

/// Strongly typed values supported by the engine.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub enum Value {
    Text(String),
    I64(i64),
    F64(f64),
    Bytes(Vec<u8>),
    Vector(Vec<f32>),
}

/// Options defining how a field should be indexed and stored.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FieldOptions {
    pub stored: bool,
    pub indexed: bool,
    pub vectorized: bool,
}

impl Default for FieldOptions {
    fn default() -> Self {
        Self {
            stored: true,
            indexed: true,
            vectorized: false,
        }
    }
}

/// Represents a uniquely identified field within the schema.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct FieldId(pub u32);

/// Defines the overall schema of an index.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Schema {
    fields: HashMap<String, FieldId>,
    options: HashMap<FieldId, FieldOptions>,
    names: HashMap<FieldId, String>,
    next_id: u32,
}

impl Schema {
    pub fn new() -> Self {
        Self {
            fields: HashMap::new(),
            options: HashMap::new(),
            names: HashMap::new(),
            next_id: 0,
        }
    }

    pub fn get_field_id(&self, name: &str) -> Option<FieldId> {
        self.fields.get(name).copied()
    }

    pub fn get_field_options(&self, id: FieldId) -> Option<&FieldOptions> {
        self.options.get(&id)
    }
}

/// Builder for creating schemas fluently.
pub struct SchemaBuilder {
    schema: Schema,
}

impl SchemaBuilder {
    pub fn new() -> Self {
        Self { schema: Schema::new() }
    }

    pub fn add_text_field(mut self, name: &str, options: FieldOptions) -> Self {
        let id = FieldId(self.schema.next_id);
        self.schema.next_id += 1;
        self.schema.fields.insert(name.to_string(), id);
        self.schema.options.insert(id, options);
        self.schema.names.insert(id, name.to_string());
        self
    }

    // Additional add_*_field methods would go here (I64, F64, Vector).

    pub fn build(self) -> Arc<Schema> {
        Arc::new(self.schema)
    }
}

/// A single row in the search engine.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Document {
    fields: HashMap<FieldId, Vec<Value>>,
}

impl Document {
    pub fn new() -> Self {
        Self {
            fields: HashMap::new(),
        }
    }

    pub fn add_value(&mut self, field: FieldId, value: Value) {
        self.fields.entry(field).or_default().push(value);
    }

    pub fn get_values(&self, field: FieldId) -> Option<&Vec<Value>> {
        self.fields.get(&field)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_schema_builder_and_doc() {
        let schema = SchemaBuilder::new()
            .add_text_field("title", FieldOptions { stored: true, indexed: true, vectorized: false })
            .build();
        
        let title_field = schema.get_field_id("title").unwrap();
        
        let mut doc = Document::new();
        doc.add_value(title_field, Value::Text("Hello World".to_string()));
        
        let vals = doc.get_values(title_field).unwrap();
        assert_eq!(vals.len(), 1);
        assert_eq!(vals[0], Value::Text("Hello World".to_string()));
    }
}
