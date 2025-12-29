import { Link, useLocation } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { HomeIcon, BarChart3Icon, UsersIcon, MailIcon } from "lucide-react";

export function SiteNavigation() {
  const location = useLocation();

  const navItems = [
    { path: "/", label: "Home", icon: HomeIcon },
    { path: "/statistics", label: "Statistics", icon: BarChart3Icon },
    { path: "/team", label: "Team", icon: UsersIcon },
    { path: "/contact", label: "Contact", icon: MailIcon },
  ];

  const isActive = (path: string) => {
    if (path === "/") {
      return location.pathname === "/";
    }
    return location.pathname.startsWith(path);
  };

  return (
    <nav className="border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 sticky top-0 z-50">
      <div className="container mx-auto px-4 max-w-7xl">
        <div className="flex items-center justify-between h-16">
          {/* Logo/Title */}
          <Link
            to="/"
            className="flex items-center gap-2 font-semibold text-xl"
          >
            <div className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center">
              <UsersIcon className="w-6 h-6 text-primary" />
            </div>
            <span className="hidden sm:inline">Citizens' Assemblies Survey</span>
            <span className="sm:hidden">CA Survey</span>
          </Link>

          {/* Navigation Links */}
          <div className="flex items-center gap-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.path);

              return (
                <Link key={item.path} to={item.path}>
                  <Button
                    variant={active ? "default" : "ghost"}
                    size="default"
                    className="gap-2 text-lg"
                  >
                    <Icon className="w-5 h-5" />

                    <span className="hidden md:inline">{item.label}</span>
                  </Button>
                </Link>
              );
            })}
          </div>
        </div>
      </div>
    </nav>
  );
}
