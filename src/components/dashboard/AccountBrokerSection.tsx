import { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { redactLogin } from '../../lib/aftsApiClient';
import {
  DATA_SOURCE_LABELS,
  formatDecimalText,
  formatPersianDateTime,
  getReadinessLabel,
  SYMBOL_SPEC_FIELDS,
} from '../../lib/formatters';
import type { DashboardSnapshot, SymbolSpecDTO } from '../../types/aftsApi';
import { StatusLabel } from './StatusLabel';

interface AccountBrokerSectionProps {
  snapshot: DashboardSnapshot | null;
}

export function AccountBrokerSection({ snapshot }: AccountBrokerSectionProps) {
  const [symbolQuery, setSymbolQuery] = useState('');
  const [selectedSymbolName, setSelectedSymbolName] = useState<string>('');

  const accountRes = snapshot?.account;
  const account = accountRes?.kind === 'ok' ? accountRes.data.data ?? null : null;

  const profileRes = snapshot?.brokerProfile;
  const profile =
    profileRes?.kind === 'ok' || profileRes?.kind === 'fail_closed'
      ? profileRes.data?.profile
      : undefined;
  const mismatchedFields =
    profileRes?.kind === 'fail_closed' ? profileRes.data?.mismatched_fields ?? [] : [];

  const allSymbols = useMemo<SymbolSpecDTO[]>(() => {
    if (profile?.symbols?.length) return profile.symbols;
    if (snapshot?.symbols.kind === 'ok' && snapshot.symbols.data.symbols?.length) {
      return snapshot.symbols.data.symbols;
    }
    return [];
  }, [profile, snapshot?.symbols]);

  const filteredSymbols = useMemo(() => {
    const q = symbolQuery.trim().toLowerCase();
    if (!q) return allSymbols;
    return allSymbols.filter((s) => s.symbol.toLowerCase().includes(q));
  }, [allSymbols, symbolQuery]);

  const activeSpec = useMemo(() => {
    if (!filteredSymbols.length) return null;
    return (
      filteredSymbols.find((s) => s.symbol === selectedSymbolName) ?? filteredSymbols[0]
    );
  }, [filteredSymbols, selectedSymbolName]);

  const missingForActive = activeSpec && profile?.missing_essential_by_symbol
    ? profile.missing_essential_by_symbol[activeSpec.symbol] ?? []
    : [];

  return (
    <div className="space-y-6">
      {/* Account snapshot */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">حساب MT5 (فقط‌خواندنی و ماسک‌شده)</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              شماره حساب همیشه به شکل <span dir="ltr" className="font-mono">***&lt;last3&gt;</span> نمایش داده می‌شود.
            </p>
          </div>
          {account ? (
            <StatusLabel label="دریافت شده" tone="ok" monoDetail="GET /v1/mt5/account" />
          ) : (
            <StatusLabel
              label={
                accountRes?.kind === 'fail_closed'
                  ? getReadinessLabel(accountRes.readinessState).fa
                  : 'NOT_CONFIGURED'
              }
              tone={accountRes?.kind === 'fail_closed' ? 'warn' : 'muted'}
            />
          )}
        </div>

        {!account ? (
          <div className="mt-4 rounded-md border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
            {accountRes?.kind === 'fail_closed'
              ? accountRes.message
              : accountRes?.kind === 'unavailable'
                ? accountRes.message
                : 'اطلاعات حساب هنوز از API محلی واکشی نشده است. بروکر عملیاتی: IFC Markets (IFCMarkets-Demo).'}
          </div>
        ) : (
          <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 text-xs md:grid-cols-4">
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">شماره حساب (ماسک‌شده)</dt>
              <dd dir="ltr" className="mt-0.5 font-mono font-semibold text-slate-900">
                {redactLogin(account.login_redacted ?? account.login)}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">سرور / شرکت</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {account.server ?? 'نامشخص'} · {account.company ?? 'نامشخص'}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">ارز و نوع حساب</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {account.currency ?? 'نامشخص'} · {account.account_type ?? 'نامشخص'}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">اهرم (Leverage)</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {account.leverage ? `1:${account.leverage}` : 'نامشخص'}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">موجودی (Balance)</dt>
              <dd dir="ltr" className="mt-0.5 font-mono font-semibold text-slate-900 tabular-nums">
                {formatDecimalText(account.balance)}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">اکوئیتی (Equity)</dt>
              <dd dir="ltr" className="mt-0.5 font-mono font-semibold text-slate-900 tabular-nums">
                {formatDecimalText(account.equity)}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">مارجین استفاده‌شده</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900 tabular-nums">
                {formatDecimalText(account.margin)}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">مارجین آزاد</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900 tabular-nums">
                {formatDecimalText(account.margin_free)}
              </dd>
            </div>
          </dl>
        )}
      </div>

      {/* Broker capability profile */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              پروفایل قابلیت بروکر (P1.5 BrokerCapabilityProfile)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              بروکر عملیاتی تأییدشده: <span dir="ltr" className="font-mono font-medium">IFC Markets</span> (<span dir="ltr" className="font-mono">broker_id=ifc_markets</span> / <span dir="ltr" className="font-mono">IFCMarkets-Demo</span>)
            </p>
          </div>
          {profile ? (
            <StatusLabel
              label={profile.is_complete ? 'کامل' : 'ناقص (Fail-Closed)'}
              tone={profile.is_complete ? 'ok' : 'warn'}
              monoDetail={profile.source_status}
            />
          ) : (
            <StatusLabel label="پیکربندی نشده" tone="muted" monoDetail="NOT_CONFIGURED" />
          )}
        </div>

        {mismatchedFields.length > 0 && (
          <div className="mt-4 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-900">
            <strong>عدم تطابق Binding (PROFILE_BINDING_MISMATCH):</strong> فیلدهای{' '}
            <span dir="ltr" className="font-mono">
              {mismatchedFields.join(', ')}
            </span>{' '}
            با هویت مورد انتظار مطابقت ندارند.
          </div>
        )}

        {!profile ? (
          <div className="mt-4 rounded-md border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
            {profileRes?.kind === 'fail_closed'
              ? profileRes.message
              : 'پروفایل بروکر هنوز ثبت نشده است. سرور، لاگین، ارز حساب، اهرم و مشخصات ۲۷ فیلدی نماد تا زمان اجرای واقعی روی ویندوز در وضعیت NOT_CONFIGURED باقی می‌مانند.'}
          </div>
        ) : (
          <dl className="mt-4 grid grid-cols-1 gap-x-6 gap-y-3 text-xs md:grid-cols-3">
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">شناسه / شرکت / سرور</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {profile.broker_id} · {profile.broker_company} · {profile.broker_server}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">حساب (ماسک‌شده) / ارز / نوع</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {redactLogin(profile.account_id)} · {profile.account_currency} · {profile.account_type}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">منبع داده و نسخه پروفایل</dt>
              <dd className="mt-0.5">
                <StatusLabel
                  label={DATA_SOURCE_LABELS[profile.source_status].fa}
                  tone={DATA_SOURCE_LABELS[profile.source_status].tone}
                  monoDetail={profile.profile_version}
                />
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2">
              <dt className="text-slate-500">زمان ثبت (UTC)</dt>
              <dd dir="ltr" className="mt-0.5 font-mono text-slate-900">
                {formatPersianDateTime(profile.captured_at_utc)}
              </dd>
            </div>
            <div className="border-b border-slate-100 pb-2 md:col-span-2">
              <dt className="text-slate-500">چکیده یکپارچگی (SHA-256)</dt>
              <dd dir="ltr" className="mt-0.5 break-all font-mono text-[11px] text-slate-800">
                {profile.content_sha256 ?? 'محاسبه نشده'}
              </dd>
            </div>
          </dl>
        )}
      </div>

      {/* 27-field SymbolSpecDTO Inspector */}
      <div className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-col gap-3 border-b border-slate-100 pb-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              بازرس مشخصات ۲۷ فیلدی نماد (SymbolSpecDTO)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              تمام ۲۷ فیلد رسمی P1.5 با نمایش صریح مقادیر نامشخص (بدون مقداردهی فرضی)
            </p>
          </div>
          {allSymbols.length > 0 && (
            <div className="relative w-full sm:w-64">
              <Search className="pointer-events-none absolute top-2.5 right-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="search"
                value={symbolQuery}
                onChange={(e) => setSymbolQuery(e.target.value)}
                placeholder="جستجوی نماد..."
                aria-label="جستجوی نماد"
                className="w-full rounded-md border border-slate-300 bg-white py-1.5 pr-8 pl-3 text-xs text-slate-900 placeholder:text-slate-400"
              />
            </div>
          )}
        </div>

        {!activeSpec ? (
          <p className="mt-4 text-xs text-slate-500">
            هنوز مشخصات هیچ نمادی از بروکر دریافت نشده است.
          </p>
        ) : (
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap gap-1.5">
              {filteredSymbols.map((s) => (
                <button
                  key={s.symbol}
                  type="button"
                  onClick={() => setSelectedSymbolName(s.symbol)}
                  dir="ltr"
                  className={`rounded-md border px-2.5 py-1 font-mono text-xs transition ${
                    activeSpec.symbol === s.symbol
                      ? 'border-slate-900 bg-slate-900 text-white'
                      : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {s.symbol}
                </button>
              ))}
            </div>

            {missingForActive.length > 0 && (
              <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
                فیلدهای ضروری نامشخص در <span dir="ltr" className="font-mono font-semibold">{activeSpec.symbol}</span>:{' '}
                <span dir="ltr" className="font-mono">
                  {missingForActive.join(', ')}
                </span>
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full text-right text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-3 py-2 font-semibold">فیلد (DTO)</th>
                    <th className="px-3 py-2 font-semibold">عنوان فارسی</th>
                    <th className="px-3 py-2 font-semibold">نوع</th>
                    <th className="px-3 py-2 font-semibold">مقدار</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {SYMBOL_SPEC_FIELDS.map((field) => {
                    const raw = activeSpec[field.key];
                    const display = Array.isArray(raw)
                      ? raw.join(', ')
                      : raw === null || raw === undefined
                        ? null
                        : String(raw);
                    return (
                      <tr key={field.key} className="hover:bg-slate-50/70">
                        <td dir="ltr" className="px-3 py-2 font-mono text-slate-800">
                          {field.key}
                        </td>
                        <td className="px-3 py-2 text-slate-700">{field.labelFa}</td>
                        <td className="px-3 py-2 text-[11px] text-slate-500">
                          {field.essential ? 'ضروری' : 'تکمیلی'}
                        </td>
                        <td dir="ltr" className="px-3 py-2 font-mono tabular-nums">
                          {display === null ? (
                            <span className="text-amber-700">UNKNOWN</span>
                          ) : (
                            <span className="text-slate-900">{display}</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
