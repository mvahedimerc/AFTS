import { lazy, Suspense, useEffect, useState } from 'react';
import { Palette } from 'lucide-react';
import { OperationalDashboard } from './components/dashboard/OperationalDashboard';

const DesignLabApp = lazy(() => import('./design-lab/DesignLabApp'));

function isDesignLabLocation(): boolean {
  if (typeof window === 'undefined') return false;
  return (
    window.location.pathname === '/design-lab' ||
    window.location.pathname.startsWith('/design-lab/') ||
    window.location.hash === '#design-lab' ||
    window.location.hash.startsWith('#/design-lab')
  );
}

export default function App() {
  const [inDesignLab, setInDesignLab] = useState<boolean>(() => isDesignLabLocation());

  useEffect(() => {
    const syncRoute = () => setInDesignLab(isDesignLabLocation());
    window.addEventListener('popstate', syncRoute);
    window.addEventListener('hashchange', syncRoute);
    return () => {
      window.removeEventListener('popstate', syncRoute);
      window.removeEventListener('hashchange', syncRoute);
    };
  }, []);

  const enterDesignLab = () => {
    if (typeof window !== 'undefined') {
      try {
        window.history.pushState(null, '', '/design-lab');
      } catch {
        window.location.hash = 'design-lab';
      }
    }
    setInDesignLab(true);
  };

  const exitDesignLab = () => {
    if (typeof window !== 'undefined') {
      try {
        window.history.pushState(null, '', '/');
      } catch {
        window.location.hash = '';
      }
    }
    setInDesignLab(false);
  };

  if (inDesignLab) {
    return (
      <Suspense
        fallback={
          <div
            dir="rtl"
            className="flex min-h-screen items-center justify-center bg-slate-950 text-sm text-slate-200"
          >
            در حال بارگذاری آزمایشگاه طراحی (AFTS Design Lab)...
          </div>
        }
      >
        <DesignLabApp onExitToPhase2={exitDesignLab} />
      </Suspense>
    );
  }

  return (
    <>
      <OperationalDashboard />
      <button
        type="button"
        onClick={enterDesignLab}
        aria-label="باز کردن آزمایشگاه طراحی رابط کاربری (Design Lab)"
        className="fixed bottom-3 end-3 z-20 inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-900/95 px-3 py-1.5 text-[11px] font-medium text-slate-100 shadow-lg transition-colors hover:bg-slate-800"
      >
        <Palette className="h-3.5 w-3.5 shrink-0 text-sky-400" aria-hidden="true" />
        <span>آزمایشگاه طراحی (Design Lab)</span>
      </button>
    </>
  );
}
