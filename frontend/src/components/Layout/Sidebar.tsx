import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth, type Role } from '../../context/AuthContext';
import {
  LayoutDashboard,
  Car,
  FileText,
  Wrench,
  ShieldCheck,
  TrendingUp,
  Settings,
  Users,
  ClipboardList,
  LogOut,
  Truck,
  X
} from 'lucide-react';
import './Layout.css';

interface NavItem {
  name: string;
  path: string;
  icon: React.ReactNode;
  roles: Role[];
}

const navItems: NavItem[] = [
  { name: 'Dashboard', path: '/', icon: <LayoutDashboard size={20} />, roles: ['Admin', 'Accounts', 'Manager', 'SuperAdmin'] },
  { name: 'Vehicles', path: '/vehicles', icon: <Car size={20} />, roles: ['Admin', 'Accounts', 'Manager', 'SuperAdmin'] },
  { name: 'Trip & Fuel', path: '/trips', icon: <FileText size={20} />, roles: ['Accounts', 'Manager', 'SuperAdmin', 'Admin'] },
  { name: 'Maintenance', path: '/maintenance', icon: <Wrench size={20} />, roles: ['Admin', 'Manager', 'SuperAdmin'] },
  { name: 'Compliance', path: '/compliance', icon: <ShieldCheck size={20} />, roles: ['Admin', 'Manager', 'SuperAdmin'] },
  { name: 'TCO & Disposal', path: '/tco', icon: <TrendingUp size={20} />, roles: ['Accounts', 'Manager', 'SuperAdmin'] },
  { name: 'Audit Log', path: '/audit', icon: <ClipboardList size={20} />, roles: ['SuperAdmin', 'Manager'] },
  { name: 'Users', path: '/users', icon: <Users size={20} />, roles: ['SuperAdmin'] },
  { name: 'Settings', path: '/settings', icon: <Settings size={20} />, roles: ['SuperAdmin'] },
];

interface SidebarProps {
  isOpen?: boolean;
  onClose?: () => void;
}

export default function Sidebar({ isOpen = false, onClose }: SidebarProps) {
  const { role, logout } = useAuth();

  // Filter nav items based on user role (RBAC matrix)
  const allowedNavItems = navItems.filter((item) => role && item.roles.includes(role));

  return (
    <aside className={`sidebar ${isOpen ? 'open' : ''}`} aria-label="Main Navigation">
      <div className="sidebar-header">
        <div className="brand-lockup">
          <span className="brand-icon" aria-hidden="true">
            <Truck size={18} />
          </span>
          <h2>Eagle Security</h2>
        </div>
        {onClose && (
          <button
            type="button"
            className="sidebar-close-btn"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        )}
      </div>
      
      <nav className="sidebar-nav">
        {allowedNavItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === '/'}
            onClick={() => onClose?.()}
            className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
          >
            {item.icon}
            <span>{item.name}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <button className="logout-btn" onClick={logout}>
          <LogOut size={20} />
          <span>Logout</span>
        </button>
      </div>
    </aside>
  );
}
