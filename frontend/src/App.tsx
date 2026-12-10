import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import Login from './pages/Login/Login';
import Shell from './components/Layout/Shell';
import Dashboard from './pages/Dashboard/Dashboard';
import VehicleList from './pages/Vehicles/VehicleList';
import CompliancePage from './pages/Compliance/CompliancePage';
import MaintenancePage from './pages/Maintenance/MaintenancePage';
import TripsFuelPage from './pages/TripsFuel/TripsFuelPage';
import TCODisposalPage from './pages/TCODisposal/TCODisposalPage';
import AuditLogPage from './pages/AuditLog/AuditLogPage';
import UsersPage from './pages/Users/UsersPage';
import SettingsPage from './pages/Settings/SettingsPage';
import BluePreloader from './components/Preloader/BluePreloader';
import './index.css';

function App() {
  return (
    <AuthProvider>
      <BluePreloader />
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          
          <Route path="/" element={<Shell />}>
            <Route index element={<Dashboard />} />
            {/* Placeholder routes for future steps */}
            <Route path="vehicles" element={<VehicleList />} />
            <Route path="trips" element={<TripsFuelPage />} />
            <Route path="maintenance" element={<MaintenancePage />} />
            <Route path="compliance" element={<CompliancePage />} />
            <Route path="tco" element={<TCODisposalPage />} />
            <Route path="audit" element={<AuditLogPage />} />
            <Route path="users" element={<UsersPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
