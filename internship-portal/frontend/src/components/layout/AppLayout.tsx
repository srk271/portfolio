import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router";
import { Drawer } from "@/components/ui/Dialog";
import { pageMetaForPath } from "./nav";
import { Sidebar, SidebarContent } from "./Sidebar";
import { TopBar } from "./TopBar";

export function AppLayout() {
  const location = useLocation();
  const [navOpen, setNavOpen] = useState(false);
  const meta = pageMetaForPath(location.pathname);

  useEffect(() => {
    document.title = `${meta.title} · Internship Research Portal`;
  }, [meta.title]);

  return (
    <div className="min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[70] focus:rounded-lg focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:shadow"
      >
        Skip to content
      </a>
      <Sidebar />
      <Drawer open={navOpen} onClose={() => setNavOpen(false)} title="Navigation" side="left" widthClass="max-w-72" bare>
        <SidebarContent onNavigate={() => setNavOpen(false)} onClose={() => setNavOpen(false)} />
      </Drawer>
      <div className="lg:pl-64">
        <TopBar title={meta.title} description={meta.description} onOpenNav={() => setNavOpen(true)} />
        <main id="main" className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
