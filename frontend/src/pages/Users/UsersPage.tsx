import React, { useEffect, useState } from 'react';
import { Plus, X, Edit, Lock, UserCheck, Shield, Trash2 } from 'lucide-react';
import { getUsers, updateUser, type User } from '../../api/users';
import { getRoles, createCustomRole, deleteCustomRole, type RoleDefinition } from '../../api/phase2';
import { register } from '../../api/auth';
import '../shared.css';

export default function UsersPage() {
  const [activeTab, setActiveTab] = useState<'users' | 'roles'>('users');
  const [users, setUsers] = useState<User[]>([]);
  const [rolesList, setRolesList] = useState<RoleDefinition[]>([]);
  const [loading, setLoading] = useState(true);
  const [roleFilter, setRoleFilter] = useState('');
  
  // Modals
  const [showAddModal, setShowAddModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showRoleModal, setShowRoleModal] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [roleForm, setRoleForm] = useState({ name: '', description: '', modules: ['vehicles', 'trips'] as string[] });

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

  const fetchRoles = async () => {
    try {
      const data = await getRoles();
      setRolesList(data);
    } catch (err) {
      console.error('Failed to load roles', err);
    }
  };

  useEffect(() => {
    if (activeTab === 'roles') {
      fetchRoles();
    }
  }, [activeTab]);

  const formatApiError = (err: any, fallback: string): string => {
    const detail = err?.response?.data?.detail;
    if (Array.isArray(detail)) {
      return detail.map((d: any) => d?.msg || JSON.stringify(d)).join(', ');
    }
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (err?.code === 'ECONNABORTED') {
      return 'Request timed out. Please check if the backend server is running.';
    }
    return err?.message || fallback;
  };

  const handleCreateRole = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const permissions: Record<string, string[]> = {};
      roleForm.modules.forEach((m) => { permissions[m] = ['R', 'C', 'U']; });
      await createCustomRole({ name: roleForm.name, description: roleForm.description || undefined, permissions });
      setShowRoleModal(false);
      setRoleForm({ name: '', description: '', modules: ['vehicles', 'trips'] });
      fetchRoles();
    } catch (err: any) {
      setError(formatApiError(err, 'Failed to create role.'));
    }
  };

  const handleDeleteRole = async (roleId: string) => {
    try {
      await deleteCustomRole(roleId);
      fetchRoles();
    } catch (err) {
      alert('Could not delete role.');
    }
  };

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
      setError(formatApiError(err, 'Failed to create user.'));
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
        <h1 className="page-title">User & Role Management</h1>
        <div style={{ display: 'flex', gap: '0.75rem' }}>
          <button
            className={activeTab === 'users' ? 'primary-btn' : 'secondary-btn'}
            onClick={() => setActiveTab('users')}
          >
            Users
          </button>
          <button
            className={activeTab === 'roles' ? 'primary-btn' : 'secondary-btn'}
            onClick={() => setActiveTab('roles')}
          >
            <Shield size={16} /> Roles & Permissions
          </button>
          {activeTab === 'users' ? (
            <button className="primary-btn" onClick={() => { 
              setError('');
              setAddForm({ name: '', email: '', phone: '', password: '', role_name: 'Driver', license_no: '', license_class: '', license_expiry: '' });
              setShowAddModal(true); 
            }}>
              <Plus size={18} /> New User
            </button>
          ) : (
            <button className="primary-btn" onClick={() => { setError(''); setShowRoleModal(true); }}>
              <Plus size={18} /> Custom Role
            </button>
          )}
        </div>
      </div>

      {activeTab === 'roles' ? (
        <div className="data-table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Role Name</th>
                <th>Type</th>
                <th>Description</th>
                <th>Permissions</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {rolesList.map((r) => (
                <tr key={r.role_id}>
                  <td style={{ fontWeight: 600 }}>{r.name}</td>
                  <td>
                    <span className={`status-badge ${r.is_system_role ? 'status-active' : 'status-maintenance'}`}>
                      {r.is_system_role ? 'System' : 'Custom'}
                    </span>
                  </td>
                  <td>{r.description || '-'}</td>
                  <td style={{ fontSize: '0.82rem', color: '#475569' }}>
                    {Object.entries(r.permissions)
                      .map(([mod, perms]) => `${mod}: [${perms.join(', ')}]`)
                      .join(' • ')}
                  </td>
                  <td>
                    {!r.is_system_role && (
                      <button className="action-btn" style={{ color: '#dc2626' }} onClick={() => handleDeleteRole(r.role_id)}>
                        <Trash2 size={15} /> Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {showRoleModal && (
            <div className="modal-overlay">
              <div className="modal-content">
                <div className="modal-header">
                  <h3>Create Custom Role (FR-UM-02)</h3>
                  <button className="close-btn" onClick={() => setShowRoleModal(false)}><X size={20} /></button>
                </div>
                {error && <div className="error-banner">{error}</div>}
                <form onSubmit={handleCreateRole}>
                  <div className="form-group">
                    <label>Role Name *</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Regional Supervisor"
                      value={roleForm.name}
                      onChange={(e) => setRoleForm({ ...roleForm, name: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label>Description</label>
                    <input
                      type="text"
                      placeholder="Optional description"
                      value={roleForm.description}
                      onChange={(e) => setRoleForm({ ...roleForm, description: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label>Allowed Modules (C/R/U)</label>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', marginTop: '0.4rem' }}>
                      {['vehicles', 'trips', 'fuel', 'maintenance', 'compliance', 'tco', 'disposal', 'audit'].map((mod) => (
                        <label key={mod} style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.88rem' }}>
                          <input
                            type="checkbox"
                            checked={roleForm.modules.includes(mod)}
                            onChange={(e) => {
                              const next = e.target.checked
                                ? [...roleForm.modules, mod]
                                : roleForm.modules.filter((m) => m !== mod);
                              setRoleForm({ ...roleForm, modules: next });
                            }}
                          />
                          {mod}
                        </label>
                      ))}
                    </div>
                  </div>
                  <div className="form-actions">
                    <button type="button" className="secondary-btn" onClick={() => setShowRoleModal(false)}>Cancel</button>
                    <button type="submit" className="primary-btn">Create Role</button>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      ) : (
        <>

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
        </>
      )}
    </div>
  );
}
