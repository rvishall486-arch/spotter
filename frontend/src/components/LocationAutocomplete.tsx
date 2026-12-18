import React, { useEffect, useRef, useState } from 'react';
import { Loader2, MapPin, X } from 'lucide-react';
import { autocompleteLocation } from '../services/api';
import { useDebounce } from '../hooks/useDebounce';
import type { GeocodeCandidate } from '../types/routing';

interface LocationAutocompleteProps {
  id: string;
  label: string;
  placeholder: string;
  value: string;
  selectedCoords: { lat: number; lng: number } | null;
  demoMode: boolean;
  onChangeText: (val: string) => void;
  onSelectCandidate: (candidate: GeocodeCandidate) => void;
  error?: string;
}

export const LocationAutocomplete: React.FC<LocationAutocompleteProps> = ({
  id,
  label,
  placeholder,
  value,
  selectedCoords,
  demoMode,
  onChangeText,
  onSelectCandidate,
  error,
}) => {
  const [candidates, setCandidates] = useState<GeocodeCandidate[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [skipNextFetch, setSkipNextFetch] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const debounced = useDebounce(value, 320);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  useEffect(() => {
    if (skipNextFetch) {
      setSkipNextFetch(false);
      return;
    }
    const q = debounced.trim();
    if (q.length < 2) {
      setCandidates([]);
      return;
    }
    let active = true;
    setLoading(true);
    autocompleteLocation(q, demoMode)
      .then((res) => {
        if (!active) return;
        setCandidates(res.results || []);
        setOpen((res.results || []).length > 0);
      })
      .catch(() => {
        if (active) setCandidates([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [debounced, demoMode]);

  const handleSelect = (item: GeocodeCandidate) => {
    setSkipNextFetch(true);
    onSelectCandidate(item);
    setOpen(false);
  };

  return (
    <div className="relative" ref={containerRef}>
      <label htmlFor={id} className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
        {label}
      </label>
      <div className="relative">
        <MapPin className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          id={id}
          type="text"
          value={value}
          onChange={(e) => {
            onChangeText(e.target.value);
          }}
          onFocus={() => {
            if (candidates.length > 0) setOpen(true);
          }}
          placeholder={placeholder}
          autoComplete="off"
          className={`w-full rounded-lg border bg-white pl-9 pr-9 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 transition ${
            error
              ? 'border-red-400 focus:ring-red-200'
              : 'border-slate-300 focus:border-tealbrand focus:ring-tealbrand/20'
          }`}
        />
        {loading ? (
          <Loader2 className="w-4 h-4 text-tealbrand animate-spin absolute right-3 top-1/2 -translate-y-1/2" />
        ) : value ? (
          <button
            type="button"
            aria-label={`Clear ${label}`}
            onClick={() => {
              onChangeText('');
              setCandidates([]);
              setOpen(false);
            }}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 p-0.5"
          >
            <X className="w-4 h-4" />
          </button>
        ) : null}
      </div>

      {selectedCoords && (
        <p className="mt-1 text-[11px] font-mono text-tealbrand-dark">
          Pin locked: {selectedCoords.lat.toFixed(4)}, {selectedCoords.lng.toFixed(4)}
        </p>
      )}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}

      {open && candidates.length > 0 && (
        <ul className="absolute z-50 mt-1 w-full bg-white rounded-xl border border-slate-200 shadow-xl max-h-60 overflow-y-auto divide-y divide-slate-100">
          {candidates.map((item, idx) => (
            <li key={`${item.lat}-${item.lng}-${idx}`}>
              <button
                type="button"
                onClick={() => handleSelect(item)}
                className="w-full text-left px-3.5 py-2.5 hover:bg-slate-50 transition flex items-start gap-2.5"
              >
                <MapPin className="w-4 h-4 text-tealbrand shrink-0 mt-0.5" />
                <div className="min-w-0">
                  <div className="text-sm font-medium text-slate-900 truncate">{item.name}</div>
                  <div className="text-xs text-slate-500 truncate">{item.display_name}</div>
                </div>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};
