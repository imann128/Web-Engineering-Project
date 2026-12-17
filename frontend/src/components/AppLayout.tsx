import { Suspense, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { initials, ROLE_LABELS } from "../lib/format";
import { BreadcrumbProvider, BreadcrumbTrail } from "./Breadcrumb";
import { ClockIcon, FileIcon, FlagIcon, HomeIcon, ListIcon, LockIcon, MapIcon, UsersIcon } from "./Icons";
import { Logo } from "./Logo";
import { NotificationMenu } from "./NotificationMenu";
import { ToastProvider } from "./Toast";
import { useDropdown } from "./useDropdown";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: <HomeIcon /> },
  { to: "/models", label: "Models", icon: <ListIcon /> },
  { to: "/findings", label: "Findings", icon: <FlagIcon /> },
  { to: "/reports", label: "Reports", icon: <FileIcon /> },
  { to: "/audit-log", label: "Audit log", icon: <ClockIcon /> },
  { to: "/regulatory", label: "Regulatory reference", icon: <MapIcon /> },
];

/** Signed-in shell from the A02 design: bordeaux sidebar, sticky top bar. */
export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const account = useDropdown();
  const [search, setSearch] = useState("");

  if (!user) return null;
  const roleText = user.roles.map((r) => ROLE_LABELS[r]).join(", ") || "No role yet";

  const onSearch = (e: FormEvent) => {
    e.preventDefault();
    navigate(search.trim() ? `/models?q=${encodeURIComponent(search.trim())}` : "/models");
  };

  const signOut = () => logout();

  return (
    <ToastProvider>
      <a className="btn btn-primary btn-sm skip-link" href="#main">
        Skip to content
      </a>
      <div className="app">
        <aside className="sidebar" aria-label="App navigation">
          <Logo to="/" />
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} className={({ isActive }) => `side-link${isActive ? " active" : ""}`}>
              {item.icon}
              {item.label}
            </NavLink>
          ))}
          <div className="side-sep" aria-hidden="true" />
          {user.roles.includes("admin") && (
            <NavLink to="/admin" className={({ isActive }) => `side-link${isActive ? " active" : ""}`}>
              <UsersIcon />
              Admin
            </NavLink>
          )}
          <NavLink to="/security" className={({ isActive }) => `side-link${isActive ? " active" : ""}`}>
            <LockIcon />
            Security
          </NavLink>
          <div className="side-user">
            <div className="avatar" aria-hidden="true">
              {initials(user.name)}
            </div>
            <div>
              <div className="who">{user.name}</div>
              <span className="role-badge">{roleText}</span>
            </div>
          </div>
        </aside>
        <div>
          <BreadcrumbProvider
            render={(crumbs) => (
              <header className="topbar">
                <BreadcrumbTrail crumbs={crumbs} />
                <form role="search" aria-label="Search all models" onSubmit={onSearch} className="topbar-search">
                  <label htmlFor="global-search" className="sr-only">
                    Search models
                  </label>
                  <input
                    id="global-search"
                    className="search"
                    type="search"
                    placeholder="Search models..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </form>
                <NotificationMenu />
                <div className="menu-wrap" ref={account.wrapRef}>
                  <button
                    className="avatar-btn"
                    aria-label="Account menu"
                    aria-expanded={account.open}
                    aria-controls="dd-user"
                    onClick={() => account.setOpen(!account.open)}
                  >
                    {initials(user.name)}
                  </button>
                  <div className={`dropdown narrow${account.open ? " open" : ""}`} id="dd-user">
                    <div className="note">
                      <strong>{user.name}</strong>
                      <small>{user.email}</small>
                      <small>{roleText}</small>
                    </div>
                    <Link to="/security" onClick={() => account.setOpen(false)}>
                      Security and MFA
                    </Link>
                    <Link to="/" onClick={() => account.setOpen(false)}>
                      Public website
                    </Link>
                    <button className="dd-item" onClick={signOut}>
                      Sign out
                    </button>
                  </div>
                </div>
              </header>
            )}
          >
            <main id="main" className="main" tabIndex={-1}>
              <Suspense fallback={<p className="loading" role="status">Loading...</p>}>
                <Outlet />
              </Suspense>
            </main>
          </BreadcrumbProvider>
        </div>
      </div>
    </ToastProvider>
  );
}
