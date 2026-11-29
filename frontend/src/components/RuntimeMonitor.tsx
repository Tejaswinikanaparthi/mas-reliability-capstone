import React, { useState } from 'react';
import { Terminal, CheckCircle2, AlertTriangle, XCircle, Clock } from 'lucide-react';
import { LiveEvent } from '../types';

interface RuntimeMonitorProps {
  events: LiveEvent[];
  activeRunId: string | null;
  onClearEvents?: () => void;
}

export function RuntimeMonitor({ events, activeRunId, onClearEvents }: RuntimeMonitorProps) {
  const [filterText, setFilterText] = useState('');

  const filteredEvents = events.filter((ev) => {
    if (!filterText) return true;
    const search = filterText.toLowerCase();
    return (
      ev.stage.toLowerCase().includes(search) ||
      ev.event.toLowerCase().includes(search) ||
      ev.agent.toLowerCase().includes(search) ||
      ev.message.toLowerCase().includes(search) ||
      ev.status.toLowerCase().includes(search)
    );
  });

  const getStatusBadge = (status: string) => {
    const s = (status || '').toUpperCase();
    if (s === 'SUCCESS' || s === 'PASS' || s === 'COMPLETED') {
      return (
        <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 text-[10px] font-bold">
          <CheckCircle2 className="w-3 h-3" />
          <span>PASS</span>
        </span>
      );
    }
    if (s === 'FAIL' || s === 'FAILED' || s === 'ERROR') {
      return (
        <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-rose-950 text-rose-400 border border-rose-800 text-[10px] font-bold">
          <XCircle className="w-3 h-3" />
          <span>FAIL</span>
        </span>
      );
    }
    if (s === 'WARNING' || s === 'FLAGGED' || s === 'RECOVER') {
      return (
        <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-950 text-amber-400 border border-amber-800 text-[10px] font-bold">
          <AlertTriangle className="w-3 h-3" />
          <span>{s}</span>
        </span>
      );
    }
    if (s === 'ABSTAIN' || s === 'ABSTAINED') {
      return (
        <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-purple-950 text-purple-400 border border-purple-800 text-[10px] font-bold">
          <span>ABSTAIN</span>
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-blue-950 text-blue-300 border border-blue-800 text-[10px] font-mono">
        <Clock className="w-3 h-3" />
        <span>{s || 'INFO'}</span>
      </span>
    );
  };

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      <div className="obs-panel-header flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-emerald-400" />
          <span className="font-bold text-white text-sm">SECTION 7 — RUNTIME EVENT STREAM</span>
          <span className="text-xs px-2 py-0.5 rounded bg-gray-800 text-gray-300 font-mono">
            {events.length} events
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono">
          <input
            type="text"
            placeholder="Filter events..."
            value={filterText}
            onChange={(e) => setFilterText(e.target.value)}
            className="bg-[#070b14] border border-gray-700 rounded px-2 py-1 text-xs text-gray-200 placeholder-gray-500 w-36 focus:outline-none focus:border-blue-500"
          />
          {onClearEvents && (
            <button
              onClick={onClearEvents}
              className="px-2 py-1 rounded bg-gray-800 hover:bg-gray-700 text-gray-400 hover:text-white border border-gray-700 text-xs transition-colors"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Events Table */}
      <div className="max-h-72 overflow-y-auto font-mono text-xs">
        {filteredEvents.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            No runtime events logged yet. Click &quot;RUN RELIABILITY EXPERIMENT&quot; to begin live stream.
          </div>
        ) : (
          <table className="w-full text-left border-collapse">
            <thead className="bg-[#070b14] sticky top-0 text-[10px] text-gray-400 border-b border-gray-800">
              <tr>
                <th className="py-2 px-3 w-24">TIME</th>
                <th className="py-2 px-3 w-32">STAGE</th>
                <th className="py-2 px-3 w-32">SOURCE</th>
                <th className="py-2 px-3 w-40">EVENT</th>
                <th className="py-2 px-3 w-28">STATUS</th>
                <th className="py-2 px-3">MESSAGE</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/60">
              {filteredEvents.map((ev, idx) => {
                const timeStr = ev.timestamp?.includes('T')
                  ? ev.timestamp.split('T')[1].slice(0, 8)
                  : ev.timestamp || '00:00:00';

                return (
                  <tr key={ev.id || idx} className="hover:bg-blue-950/20 transition-colors">
                    <td className="py-2 px-3 text-gray-400 font-mono text-[11px] whitespace-nowrap">
                      {timeStr}
                    </td>
                    <td className="py-2 px-3 font-semibold text-gray-300 text-[11px]">{ev.stage}</td>
                    <td className="py-2 px-3 text-blue-400 text-[11px]">{ev.agent}</td>
                    <td className="py-2 px-3 text-gray-300 font-bold text-[11px]">{ev.event}</td>
                    <td className="py-2 px-3">{getStatusBadge(ev.status)}</td>
                    <td className="py-2 px-3 text-gray-300 leading-relaxed text-[11px]">
                      <div>{ev.message}</div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
export default RuntimeMonitor;
