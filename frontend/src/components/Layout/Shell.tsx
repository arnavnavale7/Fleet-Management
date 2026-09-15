import React from 'react';
import { Outlet, Navigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Sidebar from './Sidebar';
import NotificationBell from './NotificationBell';
import { UserCircle } from 'lucide-react';
import './Layout.css';

export default function Shell() {
  const { isAuthenticated, role, userId } = useAuth();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="shell-container">
      <Sidebar />
      <main className="main-content">
        <header className="topbar">
          <div className="topbar-right" style={{ display: 'flex', alignItems: 'center', marginLeft: 'auto' }}>
            <NotificationBell />
            <div className="user-profile">
              <span className="user-role-badge">{role}</span>
              <UserCircle size={28} color="#64748b" />
            </div>
          </div>
        </header>
        <div className="page-content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
