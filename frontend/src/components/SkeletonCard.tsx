import React from 'react';

export const DashboardSkeleton: React.FC = () => (
  <div className="space-y-6 animate-pulse">
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={i} className="bg-white rounded-xl p-5 border border-slate-200 h-28">
          <div className="h-3 w-24 bg-slate-200 rounded mb-4" />
          <div className="h-7 w-16 bg-slate-200 rounded" />
        </div>
      ))}
    </div>
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <div className="bg-white rounded-xl p-6 border border-slate-200 h-80" />
      <div className="bg-white rounded-xl p-6 border border-slate-200 h-80" />
    </div>
  </div>
);

export const PlannerResultsSkeleton: React.FC = () => (
  <div className="space-y-6 animate-pulse">
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
      {Array.from({ length: 3 }).map((_, i) => (
        <div key={i} className="bg-white rounded-xl p-5 border border-slate-200 h-64">
          <div className="h-5 w-40 bg-slate-200 rounded mb-3" />
          <div className="h-4 w-28 bg-slate-200 rounded mb-6" />
          <div className="space-y-2">
            <div className="h-3 w-full bg-slate-200 rounded" />
            <div className="h-3 w-5/6 bg-slate-200 rounded" />
            <div className="h-3 w-4/6 bg-slate-200 rounded" />
          </div>
        </div>
      ))}
    </div>
    <div className="bg-white rounded-xl border border-slate-200 h-[500px]" />
  </div>
);
