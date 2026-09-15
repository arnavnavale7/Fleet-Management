import React, { useEffect, useState } from 'react';
import { Plus, X, Edit, Lock, UserCheck } from 'lucide-react';
import { getUsers, updateUser, type User } from '../../api/users';
import { register } from '../../api/auth';
import '../shared.css';

export default function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [roleFilter, setRoleFilter] = useState('');
  
  // Modals
  const [showAddModal, setShowAddModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);

  // Forms
  const [addForm, setAddForm] = useState({
    name: '', email: '', phone: '', password: '', role_name: 'Driver',
    license_no: '', license_class: '', license_expiry: ''
  });
  const [editForm, setEditForm] = useState({
    name: '', phone: '', role_name: '', status: '',
    license_no: '', license_class: '', license_expiry: ''
  });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const fetchUsers = async () => {
    setLoading(true);
    try {
      const res = await getUsers({ role_name: roleFilter || undefined, limit: 100 });
      setUsers(res.users);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, [roleFilter]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSaving(true);
    try {
      await register({
        name: addForm.name,
        email: addForm.email,
        phone: addForm.phone || undefined,
        password: addForm.password,
        role_name: addForm.role_name,
        license_no: addForm.license_no || undefined,
        license_class: addForm.license_class || undefined,
        license_expiry: addForm.license_expiry || undefined,
      });
      setShowAddModal(false);
      fetchUsers();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create user.');
    } finally {
      setSaving(false);
    }
  };

  const openEdit = (user: User) => {
    setEditingUser(user);
    setEditForm({
      name: user.name,
      phone: user.phone || '',
      role_name: user.role,
      status: user.status,
      license_no: user.driver_profile?.license_no || '',
      license_class: user.driver_profile?.license_class || '',
      license_expiry: user.driver_profile?.license_expiry || '',
    });
    setShowEditModal(true);
  };

  const handleEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser) return;
    setError('');
    setSaving(true);
    try {
      await updateUser(editingUser.user_id, {
        name: editForm.name,
        phone: editForm.phone || undefined,
        role_name: editForm.role_name,
        status: editForm.status,
        license_no: editForm.license_no || undefined,
        license_class: editForm.license_class || undefined,
        license_expiry: editForm.license_expiry || undefined,
      });
      setShowEditModal(false);
      fetchUsers();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update user.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">User Management</h1>
        <button className="primary-btn" onClick={() => { 
          setError('');
          setAddForm({ name: '', email: '', phone: '', password: '', role_name: 'Driver', license_no: '', license_class: '', license_expiry: '' });
          setShowAddModal(true); 
        }}>
          <Plus size={18} /> New User
        </button>
      </div>

      <div className="filter-bar">
        <select className="filter-select" value={roleFilter} onChange={e => setRoleFilter(e.target.value)}>
          <option value="">All Roles</option>
          <option value="Driver">Driver</option>
          <option value="Admin">Admin</option>
          <option value="Accounts">Accounts</option>
          <option value="Manager">Manager</option>
          <option value="SuperAdmin">SuperAdmin</option>
        </select>
      </div>

      <div className="data-table-container">
        <table className="data-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Status</th>
              <th>Joined</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={6} style={{ textAlign: 'center', padding: '2rem' }}>Loading...</td></tr>
            ) : users.map(u => (
              <tr key={u.user_id}>
                <td style={{ fontWeight: 600 }}>{u.name}</td>
                <td>{u.email}</td>
                <td><span className="user-role-badge">{u.role}</span></td>
                <td>
                  {u.status === 'Active' ? (
                    <span style={{ color: '#16a34a', display: 'flex', alignItems: 'center', gap: '0.25rem' }}><UserCheck size={14}/> Active</span>
                  ) : (
                    <span style={{ color: '#ef4444', display: 'flex', alignItems: 'center', gap: '0.25rem' }}><Lock size={14}/> Deactivated</span>
                  )}
                </td>
                <td>{u.created_at.split('T')[0]}</td>
                <td>
                  <button className="action-btn" onClick={() => openEdit(u)}>
                    <Edit size={16} /> Edit
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* ADD MODAL */}
      {showAddModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Create New User</h3>
              <button className="close-btn" onClick={() => setShowAddModal(false)}><X size={22} /></button>
            </div>
            {error && <div className="error-banner">{error}</div>}
            <form onSubmit={handleAdd}>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Full Name *</label>
                  <input required value={addForm.name} onChange={e => setAddForm({...addForm, name: e.target.value})} />
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Email *</label>
                  <input type="email" required value={addForm.email} onChange={e => setAddForm({...addForm, email: e.target.value})} />
                </div>
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Role *</label>
                  <select value={addForm.role_name} onChange={e => setAddForm({...addForm, role_name: e.target.value})}>
                    <option>Driver</option>
                    <option>Admin</option>
                    <option>Accounts</option>
                    <option>Manager</option>
                    <option>SuperAdmin</option>
                  </select>
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Password *</label>
                  <input type="password" required value={addForm.password} onChange={e => setAddForm({...addForm, password: e.target.value})} />
                </div>
              </div>
              
              {addForm.role_name === 'Driver' && (
                <div style={{ background: '#f8fafc', padding: '1rem', borderRadius: '8px', marginBottom: '1rem' }}>
                  <h4 style={{ margin: '0 0 1rem 0', fontSize: '0.9rem', color: '#64748b' }}>Driver Details</h4>
                  <div style={{ display: 'flex', gap: '1rem' }}>
                    <div className="form-group" style={{ flex: 1 }}>
                      <label>License No.</label>
                      <input value={addForm.license_no} onChange={e => setAddForm({...addForm, license_no: e.target.value})} />
                    </div>
                    <div className="form-group" style={{ flex: 1 }}>
                      <label>License Class</label>
                      <input placeholder="e.g. LMV" value={addForm.license_class} onChange={e => setAddForm({...addForm, license_class: e.target.value})} />
                    </div>
                    <div className="form-group" style={{ flex: 1 }}>
                      <label>Expiry Date</label>
                      <input type="date" value={addForm.license_expiry} onChange={e => setAddForm({...addForm, license_expiry: e.target.value})} />
                    </div>
                  </div>
                </div>
              )}

              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowAddModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn" disabled={saving}>{saving ? 'Saving...' : 'Create'}</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EDIT MODAL */}
      {showEditModal && editingUser && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Edit User: {editingUser.name}</h3>
              <button className="close-btn" onClick={() => setShowEditModal(false)}><X size={22} /></button>
            </div>
            {error && <div className="error-banner">{error}</div>}
            <form onSubmit={handleEdit}>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Full Name *</label>
                  <input required value={editForm.name} onChange={e => setEditForm({...editForm, name: e.target.value})} />
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Phone</label>
                  <input value={editForm.phone} onChange={e => setEditForm({...editForm, phone: e.target.value})} />
                </div>
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Role *</label>
                  <select value={editForm.role_name} onChange={e => setEditForm({...editForm, role_name: e.target.value})}>
                    <option>Driver</option>
                    <option>Admin</option>
                    <option>Accounts</option>
                    <option>Manager</option>
                    <option>SuperAdmin</option>
                  </select>
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Status *</label>
                  <select value={editForm.status} onChange={e => setEditForm({...editForm, status: e.target.value})}>
                    <option>Active</option>
                    <option>Deactivated</option>
                  </select>
                </div>
              </div>
              
              {editForm.role_name === 'Driver' && (
                <div style={{ background: '#f8fafc', padding: '1rem', borderRadius: '8px', marginBottom: '1rem' }}>
                  <h4 style={{ margin: '0 0 1rem 0', fontSize: '0.9rem', color: '#64748b' }}>Driver Details</h4>
                  <div style={{ display: 'flex', gap: '1rem' }}>
                    <div className="form-group" style={{ flex: 1 }}>
                      <label>License No.</label>
                      <input value={editForm.license_no} onChange={e => setEditForm({...editForm, license_no: e.target.value})} />
                    </div>
                    <div className="form-group" style={{ flex: 1 }}>
                      <label>License Class</label>
                      <input value={editForm.license_class} onChange={e => setEditForm({...editForm, license_class: e.target.value})} />
                    </div>
                    <div className="form-group" style={{ flex: 1 }}>
                      <label>Expiry Date</label>
                      <input type="date" value={editForm.license_expiry} onChange={e => setEditForm({...editForm, license_expiry: e.target.value})} />
                    </div>
                  </div>
                </div>
              )}

              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowEditModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn" disabled={saving}>{saving ? 'Saving...' : 'Update'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
