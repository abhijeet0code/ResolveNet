import { useEffect, useState } from "react";
import { useSelector } from "react-redux";
import { NavLink } from "react-router-dom";
import axiosInstance from "../../config/axiosInstance";
import {
  Home,
  Building2,
  Search,
  FilePlus2,
  MessageCircleWarning,
  Swords,
  User,
  ArrowLeftRight,
} from "lucide-react";

const navItems = [
  { label: "Home", icon: Home, path: "/dashboard" },
  { label: "Government", icon: MessageCircleWarning, path: "/dashboard/government" },
  { label: "Organization verification", icon: Building2, path: "/dashboard/organization-verification" },
  { label: "Search", icon: Search, path: "/dashboard/search" },
  { label: "Report", icon: FilePlus2, path: "/dashboard/create" },
  { label: "Complaints", icon: MessageCircleWarning, path: "/dashboard/complaints" },
  { label: "Challenges", icon: Swords, path: "/dashboard/challenges" },
  { label: "Profile", icon: User, path: "/dashboard/profile" },
];

const Sidebar = () => {
  const [expanded, setExpanded] = useState(false);
  const user = useSelector((state) => state.auth.user || {});
  const [serverUser, setServerUser] = useState(null);

  useEffect(() => {
    let active = true;
    if (typeof user.can_review_government_requests === "boolean") {
      setServerUser(user);
      return () => { active = false; };
    }
    axiosInstance.get("/api/auth/me/")
      .then(({ data }) => { if (active) setServerUser(data); })
      .catch(() => { if (active) setServerUser(user); });
    return () => { active = false; };
  }, [user.id, user.can_review_government_requests]);

  const effectiveUser = serverUser || user;
  const canReviewGovernment = Boolean(effectiveUser.can_review_government_requests);
  const profile = effectiveUser.profile;
  const canAccessGovernment = Boolean(
    canReviewGovernment ||
    profile?.role === "official" ||
    profile?.occupation === "government_official"
  );
  const organizationEligibleOccupations = [
    "citizen",
    "government_official",
    "working_professional",
    "private_sector",
  ];
  const canAccessOrganizationVerification = Boolean(
    canReviewGovernment ||
    organizationEligibleOccupations.includes(profile?.occupation)
  );
  const visibleNavItems = navItems
    .filter((item) => {
      if (item.path === "/dashboard/government") return canAccessGovernment;
      if (item.path === "/dashboard/organization-verification") return canAccessOrganizationVerification;
      return true;
    })
    .map((item) => {
      if (item.path === "/dashboard/government" && canReviewGovernment) {
        return { ...item, label: "Verify Officials" };
      }
      if (item.path === "/dashboard/organization-verification" && canReviewGovernment) {
        return { ...item, label: "Verify Organizations" };
      }
      return item;
    });

  return (
    <>
      {/* Desktop / tablet sidebar - full height, no scroll, expands on toggle click */}
      <aside
        className={`hidden sm:flex h-full shrink-0 bg-background border-r border-border flex-col justify-between transition-all duration-300 ease-[cubic-bezier(0.4,0,0.2,1)] ${
          expanded ? "w-56" : "w-20"
        }`}
      >
        <nav className="flex flex-col gap-1 px-3 pt-6">
          {visibleNavItems.map((item) => (
            <NavLink
              key={item.label}
              to={item.path}
              end={item.path === "/dashboard"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-2 py-3 rounded-md transition-colors ${
                  isActive
                    ? "bg-secondary text-text-primary"
                    : "text-text-secondary hover:bg-secondary hover:text-text-primary"
                }`
              }
            >
              <item.icon className="w-5 h-5 shrink-0" strokeWidth={1.5} />
              {expanded && (
                <span className="text-sm font-medium whitespace-nowrap">
                  {item.label}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="px-3 pb-6 flex flex-col gap-3">
          <button
            onClick={() => setExpanded((prev) => !prev)}
            className="flex items-center gap-3 px-2 py-2 text-text-secondary hover:text-text-primary transition-colors"
          >
            <ArrowLeftRight className="w-5 h-5 shrink-0" strokeWidth={1.5} />
          </button>

          <button className="bg-primary text-white text-sm font-medium rounded-md px-3 py-2 text-center whitespace-nowrap overflow-hidden">
            {expanded ? "Terms & Conditions" : "T&C"}
          </button>
        </div>
      </aside>

      {/* Mobile - fixed bottom tab bar, icons only (Instagram style) */}
      <nav className="sm:hidden fixed bottom-0 left-0 right-0 bg-surface border-t border-border flex items-center justify-around py-2 z-50">
        {visibleNavItems.map((item) => (
          <NavLink
            key={item.label}
            to={item.path}
            end={item.path === "/dashboard"}
            aria-label={item.label}
            className={({ isActive }) =>
              `flex items-center justify-center p-2 transition-colors ${
                isActive ? "text-primary" : "text-text-secondary hover:text-text-primary"
              }`
            }
          >
            <item.icon className="w-6 h-6" strokeWidth={1.5} />
          </NavLink>
        ))}
      </nav>
    </>
  );
};

export default Sidebar;