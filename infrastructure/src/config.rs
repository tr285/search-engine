use std::collections::HashMap;
use std::sync::{Arc, RwLock};

/// Simulates a distributed configuration store (like ZooKeeper, etcd, or Consul).
#[derive(Debug, Clone)]
pub struct DistributedConfig {
    store: Arc<RwLock<HashMap<String, String>>>,
}

impl DistributedConfig {
    pub fn new() -> Self {
        Self {
            store: Arc::new(RwLock::new(HashMap::new())),
        }
    }

    pub fn set(&self, key: &str, value: &str) {
        if let Ok(mut lock) = self.store.write() {
            lock.insert(key.to_string(), value.to_string());
        }
    }

    pub fn get(&self, key: &str) -> Option<String> {
        if let Ok(lock) = self.store.read() {
            lock.get(key).cloned()
        } else {
            None
        }
    }
}

impl Default for DistributedConfig {
    fn default() -> Self {
        Self::new()
    }
}
