import React, { useState, useEffect } from 'react';
import { X } from 'lucide-react';
import { createVehicle } from '../../api/vehicles';
import { getUsers, type User } from '../../api/users';
import './Vehicles.css';

interface AddVehicleModalProps {
  onClose: () => void;
  onSuccess: () => void;
}

export default function AddVehicleModal({ onClose, onSuccess }: AddVehicleModalProps) {
  const [formData, setFormData] = useState({
    registration_no: '',
    vehicle_type: '4W',
    fuel_type: 'Petrol',
    make: '',
    model: '',
    year: new Date().getFullYear(),
    purchase_cost: 0,
    assigned_driver_id: ''
  });
  
  const [drivers, setDrivers] = useState<User[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchDrivers = async () => {
      try {
        const data = await getUsers({ role_name: 'Driver' });
        setDrivers(data.users || []);
      } catch (err) {
        console.warn('Could not load drivers list for modal', err);
      }
    };
    fetchDrivers();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    const cleanReg = formData.registration_no.replace(/[\s-]/g, '').toUpperCase();
    if (!/^[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{4}$/.test(cleanReg)) {
      setError('Enter a valid registration number (e.g. MH12AB1234).');
      return;
    }
    if (formData.make.trim().length < 2 || formData.model.trim().length < 2) {
      setError('Please enter a valid Make and Model (at least 2 characters each).');
      return;
    }

    setLoading(true);

    try {
      await createVehicle({
        ...formData,
        registration_no: cleanReg,
        make: formData.make.trim(),
        model: formData.model.trim(),
        purchase_cost: Number(formData.purchase_cost),
        year: Number(formData.year),
        assigned_driver_id: formData.assigned_driver_id ? formData.assigned_driver_id : undefined
      });
      onSuccess();
    } catch (err: any) {
      if (err.response?.status === 409) {
        setError('A vehicle with this registration number already exists.');
      } else {
        setError(err.response?.data?.detail || 'Failed to create vehicle.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <div className="modal-header">
          <h3>Add New Vehicle</h3>
          <button className="close-btn" onClick={onClose}><X size={24} /></button>
        </div>

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label>Registration Number *</label>
            <input
              type="text"
              required
              placeholder="e.g. MH12AB1234"
              value={formData.registration_no}
              onChange={(e) => setFormData({...formData, registration_no: e.target.value.toUpperCase()})}
            />
          </div>

          <div style={{ display: 'flex', gap: '1rem' }}>
            <div className="form-group" style={{ flex: 1 }}>
              <label>Vehicle Type *</label>
              <select
                value={formData.vehicle_type}
                onChange={(e) => setFormData({...formData, vehicle_type: e.target.value})}
              >
                <option value="2W">2W</option>
                <option value="4W">4W</option>
                <option value="LCV">LCV</option>
                <option value="HCV">HCV</option>
                <option value="Other">Other</option>
              </select>
            </div>
            
            <div className="form-group" style={{ flex: 1 }}>
              <label>Fuel Type *</label>
              <select
                value={formData.fuel_type}
                onChange={(e) => setFormData({...formData, fuel_type: e.target.value})}
              >
                <option value="Petrol">Petrol</option>
                <option value="Diesel">Diesel</option>
                <option value="Electric">Electric</option>
                <option value="CNG">CNG</option>
                <option value="Hybrid">Hybrid</option>
              </select>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '1rem' }}>
            <div className="form-group" style={{ flex: 1 }}>
              <label>Make *</label>
              <input
                type="text"
                required
                minLength={2}
                placeholder="e.g. Tata"
                value={formData.make}
                onChange={(e) => setFormData({...formData, make: e.target.value})}
              />
            </div>
            <div className="form-group" style={{ flex: 1 }}>
              <label>Model *</label>
              <input
                type="text"
                required
                minLength={2}
                placeholder="e.g. Nexon"
                value={formData.model}
                onChange={(e) => setFormData({...formData, model: e.target.value})}
              />
            </div>
          </div>

          <div style={{ display: 'flex', gap: '1rem' }}>
            <div className="form-group" style={{ flex: 1 }}>
              <label>Year</label>
              <input
                type="number"
                value={formData.year}
                onChange={(e) => setFormData({...formData, year: parseInt(e.target.value)})}
              />
            </div>
            <div className="form-group" style={{ flex: 1 }}>
              <label>Purchase Cost (₹) *</label>
              <input
                type="number"
                required
                min="0"
                value={formData.purchase_cost}
                onChange={(e) => setFormData({...formData, purchase_cost: parseFloat(e.target.value)})}
              />
            </div>
          </div>

          <div className="form-group">
            <label>Assigned Driver (Optional)</label>
            <select
              value={formData.assigned_driver_id}
              onChange={(e) => setFormData({...formData, assigned_driver_id: e.target.value})}
            >
              <option value="">-- None (Unassigned) --</option>
              {drivers.map(d => (
                <option key={d.user_id} value={d.user_id}>
                  {d.name} ({d.email})
                </option>
              ))}
            </select>
          </div>

          <div className="form-actions">
            <button type="button" className="secondary-btn" onClick={onClose}>Cancel</button>
            <button type="submit" className="primary-btn" disabled={loading}>
              {loading ? 'Saving...' : 'Add Vehicle'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
