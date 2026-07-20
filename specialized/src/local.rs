/// Represents a geographical coordinate.
#[derive(Debug, Clone, Copy)]
pub struct GeoCoordinate {
    pub latitude: f64,
    pub longitude: f64,
}

impl GeoCoordinate {
    /// Computes the Haversine distance between two coordinates in kilometers.
    pub fn distance_km_to(&self, other: &GeoCoordinate) -> f64 {
        let earth_radius_km = 6371.0;
        
        let d_lat = (other.latitude - self.latitude).to_radians();
        let d_lon = (other.longitude - self.longitude).to_radians();
        
        let lat1 = self.latitude.to_radians();
        let lat2 = other.latitude.to_radians();
        
        let a = (d_lat / 2.0).sin().powi(2) + 
                (d_lon / 2.0).sin().powi(2) * lat1.cos() * lat2.cos();
        let c = 2.0 * a.sqrt().atan2((1.0 - a).sqrt());
        
        earth_radius_km * c
    }
}

/// A specialized search trait for querying locations.
pub trait LocalSearch {
    fn search_within_radius(&self, center: &GeoCoordinate, radius_km: f64) -> Vec<String>; // Returns POI IDs
}
