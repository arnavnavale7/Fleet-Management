import React, { useState } from 'react';
import { Outlet, Navigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Sidebar from './Sidebar';
import NotificationBell from './NotificationBell';
import { Menu, UserCircle } from 'lucide-react';
import './Layout.css';

export default function Shell() {
  const { isAuthenticated, role } = useAuth();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="shell-container">
      {mobileNavOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setMobileNavOpen(false)}
          aria-hidden="true"
        />
      )}
      <Sidebar isOpen={mobileNavOpen} onClose={() => setMobileNavOpen(false)} />
      <main className="main-content">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={20} />
            </button>
            <span className="topbar-brand-mobile">Eagle Security</span>
          </div>
          <div className="topbar-right">
            <NotificationBell />
            <div className="user-profile">
              <span className="user-role-badge">{role}</span>
              <UserCircle size={26} color="var(--text-muted)" aria-hidden="true" />
            </div>
          </div>
        </header>
        <div className="page-content">
          <div className="page-container fade-in">
            <Outlet />
          </div>
        </div>
      </main>
    </div>
  );
}
