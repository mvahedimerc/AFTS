import React, { useState } from 'react';
import readmeRaw from '../../README.md?raw';
import specRaw from '../../docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md?raw';
import promptRaw from '../../docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md?raw';

const DOCS = [
  {
    id: 'spec',
    label: 'System Design Spec v1.1',
    path: 'docs/architecture/AFTS_Master_System_Design_Specification_v1.1.md',
    rtl: true,
    content: specRaw,
  },
  {
    id: 'prompt',
    label: 'Software Dev Prompt v1.1',
    path: 'docs/development/AFTS_Master_Software_Development_Prompt_v1.1.md',
    rtl: true,
    content: promptRaw,
  },
  {
    id: 'readme',
    label: 'README.md',
    path: 'README.md',
    rtl: false,
    content: readmeRaw,
  },
] as const;

export const DocViewer: React.FC = () => {
  const [selectedId, setSelectedId] = useState<(typeof DOCS)[number]['id']>('spec');
  const [query, setQuery] = useState('');

  const activeDoc = DOCS.find((d) => d.id === selectedId) ?? DOCS[0];
  const lines = activeDoc.content.split('\n');
  const filteredLines = query.trim()
    ? lines.filter((line) => line.toLowerCase().includes(query.trim().toLowerCase()))
    : lines;

  return (
    <div className="rounded-lg border border-slate-200 bg-white">
      <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-2">
          {DOCS.map((doc) => (
            <button
              key={doc.id}
              type="button"
              onClick={() => setSelectedId(doc.id)}
              className={`rounded border px-3 py-1.5 text-xs font-medium transition ${
                doc.id === selectedId
                  ? 'border-slate-900 bg-slate-900 text-white'
                  : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              {doc.label}
            </button>
          ))}
        </div>
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter lines..."
          className="w-full rounded border border-slate-300 px-3 py-1.5 text-xs focus:border-slate-900 focus:outline-none sm:w-56"
        />
      </div>

      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-2 text-[11px] text-slate-500">
        <span className="font-mono">{activeDoc.path}</span>
        <span className="font-mono tabular-nums">
          {filteredLines.length} / {lines.length} lines
        </span>
      </div>

      <div className="max-h-[65vh] overflow-auto p-5" dir={activeDoc.rtl ? 'rtl' : 'ltr'}>
        <pre className="whitespace-pre-wrap break-words font-sans text-xs leading-6 text-slate-800">
          {filteredLines.length > 0 ? filteredLines.join('\n') : 'No matching lines.'}
        </pre>
      </div>
    </div>
  );
};
