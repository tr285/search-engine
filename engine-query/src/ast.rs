use serde::{Deserialize, Serialize};

/// Represents a query expression in the Abstract Syntax Tree.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub enum QueryExpr {
    /// A simple term query. Searches for documents containing the term.
    Term { field: String, term: String },
    
    /// A phrase query. Searches for documents containing the exact phrase.
    Phrase { field: String, phrase: Vec<String> },
    
    /// A range query for numeric or date fields.
    Range {
        field: String,
        gte: Option<String>,
        lte: Option<String>,
    },
    
    /// Boolean AND query. All sub-expressions must match.
    And(Vec<QueryExpr>),
    
    /// Boolean OR query. At least one sub-expression must match.
    Or(Vec<QueryExpr>),
    
    /// Boolean NOT query. The sub-expression must not match.
    Not(Box<QueryExpr>),
}

impl QueryExpr {
    pub fn term(field: impl Into<String>, term: impl Into<String>) -> Self {
        QueryExpr::Term {
            field: field.into(),
            term: term.into(),
        }
    }

    pub fn and(exprs: Vec<QueryExpr>) -> Self {
        QueryExpr::And(exprs)
    }

    pub fn or(exprs: Vec<QueryExpr>) -> Self {
        QueryExpr::Or(exprs)
    }

    pub fn not(expr: QueryExpr) -> Self {
        QueryExpr::Not(Box::new(expr))
    }
}
