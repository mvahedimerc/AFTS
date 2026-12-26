import React, { useEffect, useMemo, useState } from 'react';
import { ArrowUpDown, Columns3, Download, Search } from 'lucide-react';
import { EmptyState, ErrorState, LoadingSkeleton } from './Primitives';
import type { ViewDemoState } from '../types';

export interface DataTableColumn<T> {
  id: string;
  headerFa: string;
  align?: 'start' | 'end';
  sortable?: boolean;
  sortValue?: (row: T) => string | number;
  render: (row: T) => React.ReactNode;
}

export function DataTable<T extends { id: string }>({
  rows,
  columns,
  searchPlaceholder = 'جستجو در جدول...',
  searchText,
  pageSize = 5,
  demoState = 'populated',
  onResetState,
}: {
  rows: T[];
  columns: DataTableColumn<T>[];
  searchPlaceholder?: string;
  searchText: (row: T) => string;
  pageSize?: number;
  demoState?: ViewDemoState;
  onResetState?: () => void;
}) {
  const [query, setQuery] = useState('');
  const [sortCol, setSortCol] = useState<string | null>(null);
  const [sortAsc, setSortAsc] = useState(true);
  const [page, setPage] = useState(0);
  const [hiddenCols, setHiddenCols] = useState<Record<string, boolean>>({});
  const [showColMenu, setShowColMenu] = useState(false);
  const [exportNotice, setExportNotice] = useState(false);

  useEffect(() => {
    if (!showColMenu) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setShowColMenu(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [showColMenu]);

  const visibleCols = useMemo(
    () => columns.filter((c) => !hiddenCols[c.id]),
    [columns, hiddenCols]
  );

  const filteredSorted = useMemo(() => {
    const q = query.trim().toLowerCase();
    const base = q ? rows.filter((r) => searchText(r).toLowerCase().includes(q)) : rows;
    if (!sortCol) return base;
    const col = columns.find((c) => c.id === sortCol);
    if (!col?.sortValue) return base;
    return [...base].sort((a, b) => {
      const av = col.sortValue!(a);
      const bv = col.sortValue!(b);
      if (typeof av === 'number' && typeof bv === 'number') {
        return sortAsc ? av - bv : bv - av;
      }
      return sortAsc
        ? String(av).localeCompare(String(bv))
        : String(bv).localeCompare(String(av));
    });
  }, [columns, query, rows, searchText, sortAsc, sortCol]);

  const pageCount = Math.max(1, Math.ceil(filteredSorted.length / pageSize));
  const safePage = Math.min(page, pageCount - 1);
  const pagedRows = filteredSorted.slice(safePage * pageSize, (safePage + 1) * pageSize);

  const handleSort = (colId: string) => {
    if (sortCol === colId) {
      setSortAsc((prev) => !prev);
    } else {
      setSortCol(colId);
      setSortAsc(true);
    }
  };

  if (demoState === 'loading') {
    return <LoadingSkeleton rows={4} />;
  }
  if (demoState === 'error') {
    return (
      <ErrorState
        titleFa="خطای نمایشی در بارگذاری جدول"
        detailFa="این حالت صرفاً برای بازبینی طراحی پیام خطا فعال شده است."
        onRetry={onResetState}
      />
    );
  }
  if (demoState === 'empty') {
    return (
      <EmptyState
        titleFa="رکوردی برای نمایش وجود ندارد"
        descriptionFa="این حالت خالی برای بررسی چیدمان پیام راهنما در غیاب داده طراحی شده است."
        actionLabel={onResetState ? 'نمایش داده‌های نمونه' : undefined}
        onAction={onResetState}
      />
    );
  }

  return (
    <div className="space-y-3">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="relative min-w-[200px] flex-1 max-w-sm">
          <Search
            className="pointer-events-none absolute top-2.5 start-3 h-3.5 w-3.5"
            style={{ color: 'var(--dl-text-muted)' }}
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(0);
            }}
            placeholder={searchPlaceholder}
            aria-label={searchPlaceholder}
            className="w-full rounded-lg border py-2 pe-3 ps-9 text-xs"
            style={{
              borderColor: 'var(--dl-border)',
              backgroundColor: 'var(--dl-surface-inset)',
              color: 'var(--dl-text-primary)',
            }}
          />
        </div>

        <div className="flex items-center gap-2">
          <div className="relative">
            <button
              type="button"
              onClick={() => setShowColMenu((v) => !v)}
              aria-expanded={showColMenu}
              className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium"
              style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-secondary)' }}
            >
              <Columns3 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>ستون‌ها</span>
            </button>
            {showColMenu && (
              <div
                className="dl-glass-elevated absolute end-0 z-30 mt-1.5 w-44 rounded-lg p-2"
                role="menu"
              >
                {columns.map((c) => (
                  <label
                    key={c.id}
                    className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-xs"
                    style={{ color: 'var(--dl-text-primary)' }}
                  >
                    <input
                      type="checkbox"
                      checked={!hiddenCols[c.id]}
                      onChange={() =>
                        setHiddenCols((prev) => ({ ...prev, [c.id]: !prev[c.id] }))
                      }
                    />
                    <span>{c.headerFa}</span>
                  </label>
                ))}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => {
              setExportNotice(true);
              window.setTimeout(() => setExportNotice(false), 2200);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium"
            style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-secondary)' }}
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>پیش‌نمایش خروجی</span>
          </button>
        </div>
      </div>

      {exportNotice && (
        <div
          role="status"
          className="rounded-lg border px-3 py-2 text-[11px]"
          style={{
            borderColor: 'var(--dl-synthetic-border)',
            backgroundColor: 'var(--dl-synthetic-bg)',
            color: 'var(--dl-warn)',
          }}
        >
          خروجی فقط به‌عنوان پیش‌نمایش UI نمایش داده شد — هیچ فایل یا داده واقعی تولید یا صادر نشد.
        </div>
      )}

      {/* Dense solid table surface (readable over glassmorphic canvas) */}
      <div className="dl-solid overflow-x-auto rounded-xl">
        <table className="w-full text-xs">
          <thead
            className="sticky top-0 border-b"
            style={{
              borderColor: 'var(--dl-border)',
              backgroundColor: 'var(--dl-surface-elevated)',
              color: 'var(--dl-text-muted)',
            }}
          >
            <tr>
              {visibleCols.map((col) => (
                <th
                  key={col.id}
                  className={`whitespace-nowrap px-3.5 py-2.5 font-semibold ${
                    col.align === 'end' ? 'text-end' : 'text-start'
                  }`}
                >
                  {col.sortable && col.sortValue ? (
                    <button
                      type="button"
                      onClick={() => handleSort(col.id)}
                      className="inline-flex items-center gap-1 hover:opacity-100"
                    >
                      <span>{col.headerFa}</span>
                      <ArrowUpDown className="h-3 w-3 opacity-70" aria-hidden="true" />
                    </button>
                  ) : (
                    col.headerFa
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y" style={{ borderColor: 'var(--dl-border)' }}>
            {pagedRows.length === 0 ? (
              <tr>
                <td
                  colSpan={visibleCols.length}
                  className="px-4 py-8 text-center"
                  style={{ color: 'var(--dl-text-muted)' }}
                >
                  موردی با عبارت جستجو‌شده پیدا نشد.
                </td>
              </tr>
            ) : (
              pagedRows.map((row) => (
                <tr key={row.id} className="dl-row-hover transition-colors">
                  {visibleCols.map((col) => (
                    <td
                      key={col.id}
                      className={`px-3.5 py-2.5 ${
                        col.align === 'end' ? 'text-end tabular-nums' : 'text-start'
                      }`}
                      style={{ color: 'var(--dl-text-primary)' }}
                    >
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {pageCount > 1 && (
        <div className="flex items-center justify-between text-[11px]" style={{ color: 'var(--dl-text-muted)' }}>
          <span className="tabular-nums">
            صفحه <bdi dir="ltr" className="font-mono">{safePage + 1} / {pageCount}</bdi> · کل موارد:{' '}
            <bdi dir="ltr" className="font-mono">{filteredSorted.length}</bdi>
          </span>
          <div className="flex gap-1.5">
            <button
              type="button"
              disabled={safePage === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              className="rounded-md border px-2.5 py-1 disabled:opacity-40"
              style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}
            >
              قبلی
            </button>
            <button
              type="button"
              disabled={safePage >= pageCount - 1}
              onClick={() => setPage((p) => Math.min(pageCount - 1, p + 1))}
              className="rounded-md border px-2.5 py-1 disabled:opacity-40"
              style={{ borderColor: 'var(--dl-border)', color: 'var(--dl-text-primary)' }}
            >
              بعدی
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
