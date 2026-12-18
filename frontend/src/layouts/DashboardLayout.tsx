import React, { useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  History,
  LayoutDashboard,
  Menu,
  Route,
  ShieldCheck,
  Truck,
  X,
} from 'lucide-react';
import { fetchHealth } from '../services/api';
import type { HealthResponse } from '../types/routing';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/planner', label: 'Route Planner & Map', icon: Route, end: false },
  { to: '/history', label: 'Route History', icon: History, end: false },
];

export const DashboardLayout: React.FC = () => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    fetchHealth()
      .then((res) => {
        setHealth(res);
        setHealthError(false);
      })
      .catch(() => {
        setHealthError(true);
      });
  }, []);

  const SidebarContent = (
    <div className="flex flex-col h-full bg-navy text-white">
      {/* Brand header */}
      <div className="px-5 py-5 border-b border-white/10 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-tealbrand flex items-center justify-center shadow-lg">
            <Truck className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="font-extrabold text-sm tracking-tight text-white">
              RouteShield Freight
            </div>
            <div className="text-[11px] text-teal-300 font-medium">
              Weather-Aware Routing
            </div>
          </div>
        </div>
        <button
          type="button"
          className="lg:hidden text-slate-300 hover:text-white"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Navigation links */}
      <nav className="flex-1 px-3 py-5 space-y-1.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                  isActive
                    ? 'bg-tealbrand text-white shadow-md'
                    : 'text-slate-300 hover:bg-white/10 hover:text-white'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* Load rules quick reference + Backend health status */}
      <div className="p-4 space-y-3 border-t border-white/10">
        <div className="rounded-xl bg-navy-900/70 p-3 border border-white/10 text-[11px] space-y-1">
          <div className="font-bold text-teal-300 flex items-center gap-1.5 mb-1">
            <ShieldCheck className="w-3.5 h-3.5" /> Heavy-Load Wind Rules
          </div>
          <div className="text-slate-300">≥55 mph → No Travel (all loads)</div>
          <div className="text-slate-300">45–54 mph + &gt;30k lb → No Travel</div>
          <div className="text-slate-300">35–44 mph + &gt;40k lb → Severe</div>
        </div>

        <div className="rounded-xl bg-white/5 px-3 py-2.5 text-xs flex items-center justify-between">
          <span className="flex items-center gap-2 text-slate-300">
            <Activity className="w-3.5 h-3.5 text-teal-300" />
            Backend API
          </span>
          {healthError ? (
            <span className="rounded-full bg-red-500/20 text-red-300 px-2 py-0.5 text-[10px] font-bold">
              OFFLINE
            </span>
          ) : health ? (
            <span className="rounded-full bg-emerald-500/20 text-emerald-300 px-2 py-0.5 text-[10px] font-bold">
              {health.demo_mode_forced ? 'DEMO' : 'ONLINE'}
            </span>
          ) : (
            <span className="text-[10px] text-slate-400">Checking...</span>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F4F7FA]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {SidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative w-64 max-w-[80vw] h-full z-10">{SidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Mobile Bar */}
        <header className="lg:hidden sticky top-0 z-30 bg-white border-b border-slate-200 px-4 py-3 flex items-center justify-between">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="p-1.5 rounded-lg text-navy hover:bg-slate-100"
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="font-bold text-navy text-sm">RouteShield Freight</span>
          <div className="w-8" />
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1480px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
