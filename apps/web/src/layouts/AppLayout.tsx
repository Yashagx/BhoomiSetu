import {
  Activity,
  AlertTriangle,
  BarChart3,
  Clock,
  Cloud,
  Database,
  FileCheck2,
  FileSearch,
  FileText,
  FlaskConical,
  FolderOpen,
  Globe,
  LayoutDashboard,
  MapPin,
  Menu,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  ShieldCheck,
  Users,
  Workflow,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { useLocation, NavLink } from "react-router-dom";
import { BrandMark } from "../components/BrandMark";
import { StatusBadge } from "../components/StatusBadge";
import type { SystemSnapshot } from "../hooks/useSystemData";
import { formatEnvironmentLabel } from "../utils/labels";

interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
  end?: boolean;
  ready?: boolean;
}

interface NavGroup {
  title: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    title: "OVERVIEW",
    items: [{ label: "Dashboard", to: "/", icon: LayoutDashboard, end: true, ready: true }],
  },
  {
    title: "INVESTIGATION",
    items: [
      { label: "Investigations", to: "/cases", icon: FolderOpen, ready: true },
      { label: "BRAHMA Control", to: "/investigation", icon: Workflow, ready: true },
      { label: "Documents", to: "/documents", icon: FileText, ready: true },
      { label: "Entity Explorer", to: "/entities", icon: Users, ready: true },
      { label: "Knowledge Graph", to: "/graph", icon: Network, ready: true },
      { label: "Discrepancies", to: "/discrepancies", icon: AlertTriangle, ready: true },
      { label: "Timeline", to: "/timeline", icon: Clock, ready: true },
    ],
  },
  {
    title: "INTELLIGENCE",
    items: [
      { label: "Verification & Critic", to: "/intelligence/verification", icon: ShieldCheck, ready: true },
      { label: "Cloud Intelligence", to: "/intelligence/cloud", icon: Cloud, ready: true },
      { label: "News Intelligence", to: "/intelligence/news", icon: Globe },
      { label: "Geospatial Intelligence", to: "/intelligence/geospatial", icon: MapPin },
    ],
  },
  {
    title: "OUTPUTS",
    items: [
      { label: "Investigation Reports", to: "/outputs/reports", icon: FileSearch, ready: true },
      { label: "Evaluation Centre", to: "/outputs/evaluation", icon: BarChart3, ready: true },
    ],
  },
  {
    title: "RESEARCH & VALIDATION",
    items: [
      { label: "Dataset Explorer", to: "/research/dataset", icon: Database, ready: true },
      { label: "Annotation Review", to: "/research/annotations", icon: FileCheck2, ready: true },
      { label: "Ground Truth", to: "/research/ground-truth", icon: FileCheck2, ready: true },
      { label: "Dataset Integrity", to: "/research/integrity", icon: ShieldCheck, ready: true },
      { label: "Experiments & Benchmarks", to: "/research/experiments", icon: FlaskConical, ready: true },
    ],
  },
  {
    title: "ADMINISTRATION",
    items: [
      { label: "System Status", to: "/system/status", icon: Activity, ready: true },
      { label: "Settings", to: "/system/settings", icon: Settings, ready: true },
    ],
  },
];

function resolveWorkspaceLabel(pathname: string): { section: string; label: string } {
  for (const g of NAV_GROUPS) {
    for (const item of g.items) {
      if (item.end ? pathname === item.to : pathname.startsWith(item.to)) {
        return { section: g.title, label: item.label };
      }
    }
  }
  if (pathname.startsWith("/cases/")) return { section: "INVESTIGATION", label: "Investigation Workspace" };
  return { section: "OVERVIEW", label: "Workspace" };
}

interface AppLayoutProps {
  system: SystemSnapshot;
  children: ReactNode;
}

export function AppLayout({ system, children }: AppLayoutProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const workspace = resolveWorkspaceLabel(location.pathname);

  const backendOnline = Boolean(system.status && !system.error);
  const envLabel = formatEnvironmentLabel(system.status?.environment);

  const renderNav = (compact: boolean, onNavigate?: () => void) => (
    <nav aria-label="Main navigation" className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
      {NAV_GROUPS.map((group) => (
        <div key={group.title}>
          {!compact && (
            <div className="px-2.5 mb-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
              {group.title}
            </div>
          )}
          <ul className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    onClick={onNavigate}
                    title={compact ? item.label : undefined}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 px-2.5 py-2 rounded-md text-sm transition-colors ${
                        isActive
                          ? "bg-navy text-white font-medium"
                          : "text-slate-700 hover:bg-slate-100"
                      } ${compact ? "justify-center" : ""}`
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    {!compact && (
                      <>
                        <span className="truncate flex-1">{item.label}</span>
                        {!item.ready && (
                          <span className="text-[10px] text-slate-400 font-normal">Soon</span>
                        )}
                      </>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen flex bg-canvas text-ink">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col bg-white border-r border-slate-200 transition-all duration-150 shrink-0 ${
          collapsed ? "w-16" : "w-64"
        }`}
      >
        <div className="h-16 px-3.5 border-b border-slate-200 flex items-center justify-between gap-2">
          <BrandMark compact={collapsed} />
        </div>
        {renderNav(collapsed)}
        <div className="border-t border-slate-200 p-2">
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="w-full flex items-center justify-center gap-2 px-2 py-2 text-xs text-slate-600 rounded-md hover:bg-slate-100 transition-colors"
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <>
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                <span>Collapse Sidebar</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Mobile Navigation Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-72 max-w-[85vw] bg-white h-full flex flex-col border-r border-slate-200 shadow-xl">
            <div className="h-16 px-4 border-b border-slate-200 flex items-center justify-between">
              <BrandMark />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="p-1.5 rounded-md text-slate-600 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNav(false, () => setMobileOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden p-2 -ml-2 rounded-md text-slate-700 hover:bg-slate-100"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="lg:hidden">
              <BrandMark compact />
            </div>
            <div className="hidden sm:block min-w-0">
              <div className="text-[10px] font-semibold tracking-wider text-slate-400 uppercase truncate">
                {workspace.section}
              </div>
              <div className="text-sm font-semibold text-navy truncate">
                {workspace.label}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap justify-end">
            <StatusBadge tone="planned" label={envLabel} />
            {system.loading ? (
              <StatusBadge tone="off" label="Checking Status..." />
            ) : backendOnline ? (
              <StatusBadge tone="ok" label="System Online" />
            ) : (
              <StatusBadge tone="warn" label="System Offline" />
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto min-w-0">
          {children}
        </main>

        <footer className="border-t border-slate-200 bg-white px-4 sm:px-6 py-3 text-[11px] text-muted flex flex-wrap justify-between gap-2">
          <span>BhoomiSetu AI — Decision-support framework (never determines legal title or fraud).</span>
          <span>{envLabel} · Standard Intelligence active</span>
        </footer>
      </div>
    </div>
  );
}
