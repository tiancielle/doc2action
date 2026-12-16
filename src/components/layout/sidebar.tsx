"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { UserRole } from "@/lib/types";
import {
  LayoutDashboard,
  FileText,
  Search,
  Upload,
  Activity,
  CheckCircle,
  BookOpen,
  CalendarClock,
  CalendarRange,
  Inbox,
  Settings,
  User,
  LogOut,
  ChevronRight,
  ChevronDown,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/auth-context";
import { useState } from "react";

const navigationItems = [
  { href: "/dashboard", label: "Tableau de bord", icon: LayoutDashboard, visibleTo: ["student", "professor", "admin"] },
  { href: "/resources", label: "Ressources", icon: FileText, visibleTo: ["student", "professor", "admin"] },
  { href: "/echeances", label: "Échéances", icon: CalendarClock, visibleTo: ["student", "professor", "admin"] },
  { href: "/mon-espace", label: "Mon espace", icon: Inbox, visibleTo: ["student", "professor", "admin"] },
  { href: "/planning", label: "Mon planning", icon: CalendarRange, visibleTo: ["student", "professor", "admin"] },
  { href: "/search", label: "Recherche intelligente", icon: Search, visibleTo: ["student", "professor", "admin"] },
  { href: "/upload", label: "Dépôts et traitements", icon: Upload, visibleTo: ["professor", "admin"] },
  { href: "/processing", label: "Dépôts et traitements", icon: Activity, visibleTo: ["professor", "admin"] },
  { href: "/review", label: "Validation IA", icon: CheckCircle, visibleTo: ["professor", "admin"] },
  { href: "/modules", label: "Modules", icon: BookOpen, visibleTo: ["student", "professor", "admin"] },
  { href: "/admin", label: "Administration", icon: Settings, visibleTo: ["admin"] },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [showDevPanel, setShowDevPanel] = useState(false);

  const currentRole = user?.role || "student";

  const visibleItems = navigationItems.filter((item) =>
    item.visibleTo.includes(currentRole)
  );

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  const handleDevRoleSwitch = (role: UserRole) => {
    // This is a dev-only feature - in production this would not exist
    window.location.href = `/login?dev-role=${role}`;
  };

  const getInitials = (name: string) => {
    return name
      .split(" ")
      .map((n) => n[0])
      .join("")
      .toUpperCase()
      .slice(0, 2);
  };

  return (
    <aside className="fixed left-0 top-0 z-40 h-screen w-64 border-r border-border bg-card">
      <div className="flex h-full flex-col">
        <div className="border-b border-border p-6">
          <Link href="/dashboard" className="flex items-center gap-2">
            <BookOpen className="h-6 w-6 text-primary" />
            <h1 className="text-xl font-bold text-primary">Smart Academic Hub</h1>
          </Link>
          <p className="mt-1 text-xs text-text-secondary">5 IASDR 3 — Groupe 1</p>
        </div>

        <nav className="flex-1 overflow-y-auto p-4">
          <ul className="space-y-1">
            {visibleItems.map((item) => {
              const Icon = item.icon;
              const isActive = pathname === item.href;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    className={cn(
                      "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                      isActive
                        ? "bg-primary/10 text-primary"
                        : "text-text-secondary hover:bg-muted hover:text-foreground"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                    {isActive && <ChevronRight className="ml-auto h-4 w-4" />}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="border-t border-border p-4">
          {/* Dev-only role switcher */}
          <div className="mb-4">
            <button
              onClick={() => setShowDevPanel(!showDevPanel)}
              className="flex items-center justify-between w-full text-xs text-text-secondary hover:text-foreground"
            >
              <span>Démo - Changer de rôle</span>
              <ChevronDown className={`h-3 w-3 transition-transform ${showDevPanel ? "rotate-180" : ""}`} />
            </button>
            {showDevPanel && (
              <div className="mt-2 space-y-1">
                <button
                  onClick={() => handleDevRoleSwitch("student")}
                  className="w-full text-left text-xs px-2 py-1 rounded hover:bg-muted"
                >
                  Étudiant
                </button>
                <button
                  onClick={() => handleDevRoleSwitch("professor")}
                  className="w-full text-left text-xs px-2 py-1 rounded hover:bg-muted"
                >
                  Professeur
                </button>
                <button
                  onClick={() => handleDevRoleSwitch("admin")}
                  className="w-full text-left text-xs px-2 py-1 rounded hover:bg-muted"
                >
                  Administrateur
                </button>
              </div>
            )}
          </div>

          {/* User profile section */}
          <div className="relative">
            <button
              onClick={() => setShowProfileMenu(!showProfileMenu)}
              className="flex items-center gap-3 w-full rounded-md bg-muted p-3 hover:bg-muted/80 transition-colors"
            >
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-primary-foreground text-sm font-medium">
                {user ? getInitials(user.fullName) : <User className="h-4 w-4" />}
              </div>
              <div className="flex-1 min-w-0 text-left">
                <p className="truncate text-sm font-medium">{user?.fullName || "Utilisateur"}</p>
                <p className="truncate text-xs text-text-secondary">
                  {currentRole === "student" ? "Étudiant" : currentRole === "professor" ? "Professeur" : "Administrateur"}
                </p>
              </div>
              <ChevronDown className={`h-4 w-4 text-text-secondary transition-transform ${showProfileMenu ? "rotate-180" : ""}`} />
            </button>

            {showProfileMenu && (
              <div className="absolute bottom-full left-0 right-0 mb-2 bg-card border border-border rounded-md shadow-lg overflow-hidden">
                <button className="w-full text-left px-3 py-2 text-sm hover:bg-muted transition-colors">
                  Mon profil
                </button>
                <button
                  onClick={handleLogout}
                  className="w-full text-left px-3 py-2 text-sm text-error hover:bg-muted transition-colors flex items-center gap-2"
                >
                  <LogOut className="h-4 w-4" />
                  Se déconnecter
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </aside>
  );
}
