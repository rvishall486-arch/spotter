import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { DashboardLayout } from './layouts/DashboardLayout';
import { DashboardPage } from './pages/DashboardPage';
import { RouteDetailsPage } from './pages/RouteDetailsPage';
import { RouteHistoryPage } from './pages/RouteHistoryPage';
import { RoutePlannerPage } from './pages/RoutePlannerPage';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<DashboardLayout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/planner" element={<RoutePlannerPage />} />
          <Route path="/history" element={<RouteHistoryPage />} />
          <Route path="/routes/:id" element={<RouteDetailsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
};

export default App;
