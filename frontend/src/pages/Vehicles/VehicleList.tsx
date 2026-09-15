import React, { useEffect, useState } from 'react';
import { Search, Plus, Filter } from 'lucide-react';
import { getVehicles, type Vehicle } from '../../api/vehicles';
import { useAuth } from '../../context/AuthContext';
import AddVehicleModal from './AddVehicleModal';
import './Vehicles.css';

export default function VehicleList() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const { role } = useAuth();
  
  // Filters
  const [search, setSearch] = useState('');
  const [fuelType, setFuelType] = useState('');
  const [vehicleType, setVehicleType] = useState('');
  const [status, setStatus] = useState('');

  const [showAddModal, setShowAddModal] = useState(false);

  const fetchVehicles = async () => {
    setLoading(true);
    try {
      const data = await getVehicles({
        search: search || undefined,
        fuel_type: fuelType || undefined,
        vehicle_type: vehicleType || undefined,
        status: status || undefined,
      });
      setVehicles(data.vehicles);
    } catch (err) {
      console.error('Failed to fetch vehicles', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Debounce search slightly
    const timer = setTimeout(() => {
      fetchVehicles();
    }, 300);
    return () => clearTimeout(timer);
  }, [search, fuelType, vehicleType, status]);

  const canAddVehicle = role === 'Admin' || role === 'SuperAdmin';

  const getStatusClass = (status: string) => {
    const s = status.toUpperCase();
    if (s.includes('ACTIVE')) return 'status-active';
    if (s.includes('MAINTENANCE')) return 'status-maintenance';
    if (s.includes('DISPOS')) return 'status-disposed';
    return '';
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Vehicles</h1>
        {canAddVehicle && (
          <button className="primary-btn" onClick={() => setShowAddModal(true)}>
            <Plus size={20} />
            Add Vehicle
          </button>
        )}
      </div>

      <div className="filter-bar">
        <div className="search-input-wrapper">
          <Search size={18} className="search-icon" />
          <input
            type="text"
            className="search-input"
            placeholder="Search registration, make, model..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        
        <select className="filter-select" value={vehicleType} onChange={(e) => setVehicleType(e.target.value)}>
          <option value="">All Types</option>
          <option value="2W">2W</option>
          <option value="4W">4W</option>
          <option value="Truck">Truck</option>
          <option value="Bus">Bus</option>
        </select>

        <select className="filter-select" value={fuelType} onChange={(e) => setFuelType(e.target.value)}>
          <option value="">All Fuels</option>
          <option value="Petrol">Petrol</option>
          <option value="Diesel">Diesel</option>
          <option value="EV">EV</option>
          <option value="CNG">CNG</option>
        </select>

        <select className="filter-select" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="MAINTENANCE">Maintenance</option>
          <option value="DISPOSED">Disposed</option>
        </select>
      </div>

      <div className="data-table-container">
        <table className="data-table">
          <thead>
            <tr>
              <th>Registration</th>
              <th>Make / Model</th>
              <th>Type</th>
              <th>Fuel</th>
              <th>Odometer</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', padding: '2rem' }}>Loading vehicles...</td>
              </tr>
            ) : vehicles.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>
                  No vehicles found.
                </td>
              </tr>
            ) : (
              vehicles.map(v => (
                <tr key={v.vehicle_id}>
                  <td style={{ fontWeight: 600 }}>{v.registration_no}</td>
                  <td>{v.make || '-'} {v.model || ''} ({v.year || '-'})</td>
                  <td>{v.vehicle_type}</td>
                  <td>{v.fuel_type}</td>
                  <td>{v.odometer_reading_current.toLocaleString()} km</td>
                  <td>
                    <span className={`status-badge ${getStatusClass(v.status)}`}>
                      {v.status}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {showAddModal && (
        <AddVehicleModal
          onClose={() => setShowAddModal(false)}
          onSuccess={() => {
            setShowAddModal(false);
            fetchVehicles();
          }}
        />
      )}
    </div>
  );
}
