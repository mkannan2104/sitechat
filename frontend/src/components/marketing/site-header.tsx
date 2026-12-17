import { Logo } from "@/components/brand/logo";
import { HeaderNav } from "./header-nav";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-50 border-b border-line/80 bg-white/85 backdrop-blur supports-[backdrop-filter]:bg-white/70">
      <div className="container-page flex h-16 items-center justify-between gap-6">
        <Logo />
        <HeaderNav />
      </div>
    </header>
  );
}
