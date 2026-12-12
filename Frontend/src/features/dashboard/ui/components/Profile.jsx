import React, { useEffect, useState } from "react";
import { useSelector } from "react-redux";
import { useLocation, useNavigate } from "react-router-dom";
import {
  MapPin,
  Link as LinkIcon,
  Grid3x3,
  Bookmark,
  Award,
  Image as ImageIcon,
  Inbox,
  ShieldCheck,
  Building2,
  Handshake,
} from "lucide-react";
import axiosInstance from "../../../../config/axiosInstance";
import GovernmentPostGrid from "./GovernmentPostGrid";

// static for now — move to backend-driven data once the badges API exists
const badgeDefs = [
  { key: "first_report", label: "First Report", tone: "accent" },
  { key: "problem_solver", label: "5 Resolved", tone: "success" },
  { key: "active_citizen", label: "Active Citizen", tone: "warning" },
];

const toneClasses = {
  accent: "bg-accent-light text-accent",
  success: "bg-success/10 text-success",
  warning: "bg-warning/10 text-warning",
};

const tabs = [
  { key: "reports", label: "Reports", icon: Grid3x3 },
  { key: "saved", label: "Saved", icon: Bookmark },
  { key: "badges", label: "Badges", icon: Award },
];

const Profile = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const user = useSelector((state) => state.auth?.user);
  const profile = user?.profile; // nested profile data from /me/
  const canRequestOrganizationVerification = Boolean(user?.can_review_government_requests)
    || ["working_professional", "government_official", "private_sector"].includes(profile?.occupation);

  const [activeTab, setActiveTab] = useState("reports");
  const [reports, setReports] = useState([]);
  const [saved, setSaved] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [governmentProfile, setGovernmentProfile] = useState(null);
  const [organization, setOrganization] = useState(null);

  // Route-state notices are one-shot feedback. Clear both the visible notice and
  // its history state so it cannot reappear when the user revisits this page.
  useEffect(() => {
    if (!location.state?.notice) return undefined;
    const timeoutId = window.setTimeout(() => {
      navigate(location.pathname, { replace: true, state: null });
    }, 4000);
    return () => window.clearTimeout(timeoutId);
  }, [location.key, location.pathname, location.state?.notice, navigate]);

  useEffect(() => {
    if (!user?.id) return;
    let active = true;
    axiosInstance.get(`/api/auth/profiles/${user.id}/`)
      .then((response) => { if (active) setGovernmentProfile(response.data); })
      .catch(() => { if (active) setGovernmentProfile(null); });
    return () => { active = false; };
  }, [user?.id]);

  useEffect(() => {
    if (!user?.id) return undefined;
    let active = true;
    axiosInstance.get("/api/organizations/mine/")
      .then((response) => { if (active) setOrganization(response.data.organization); })
      .catch(() => { if (active) setOrganization(null); });
    return () => { active = false; };
  }, [user?.id]);

  const isVerifiedGovernmentOfficial = Boolean(governmentProfile?.is_government_official);
  useEffect(() => {
    if (isVerifiedGovernmentOfficial && activeTab === "badges") setActiveTab("reports");
  }, [isVerifiedGovernmentOfficial, activeTab]);

  const profileTabs = isVerifiedGovernmentOfficial
    ? [
        { key: "reports", label: "Reports", icon: Grid3x3 },
        { key: "saved", label: "Saved", icon: Bookmark },
        { key: "tagged", label: "Tagged Posts", icon: Building2 },
        { key: "collaborations", label: "Collaborations", icon: Handshake },
      ]
    : tabs;

  // fetch "my reports" once on mount
  useEffect(() => {
    const fetchReports = async () => {
      setLoading(true);
      setError("");
      try {
        const res = await axiosInstance.get("/api/posts/mine/");
        setReports(res.data.results || res.data);
      } catch {
        setError("Couldn't load your reports.");
      } finally {
        setLoading(false);
      }
    };
    fetchReports();
  }, []);

  // lazy-fetch saved reports only the first time that tab is opened
  useEffect(() => {
    if (activeTab !== "saved" || saved.length) return;
    const fetchSaved = async () => {
      setLoading(true);
      setError("");
      try {
        const res = await axiosInstance.get("/reports/saved/");
        setSaved(res.data);
      } catch {
        setError("Couldn't load saved reports.");
      } finally {
        setLoading(false);
      }
    };
    fetchSaved();
  }, [activeTab, saved.length]);

  const stats = [
    { label: "Reports", value: reports.length },
    { label: "Resolved", value: reports.filter((r) => r.status === "resolved").length },
    { label: "Impact Pts", value: user?.impact_points ?? 0 },
  ];

  const activeItems = activeTab === "reports" ? reports : activeTab === "saved" ? saved : [];
  const showGrid = activeTab === "reports" || activeTab === "saved";
  const isLoading = loading && showGrid;

  return (
    <div className="min-h-screen bg-background">
      <div className="max-w-3xl mx-auto px-4 pt-6 sm:px-6 sm:pt-8">
        {location.state?.notice && <div role="status" className="mt-5 rounded-lg border border-border bg-surface px-4 py-3 text-sm text-text-secondary">{location.state.notice}</div>}
        {/* Profile identity stays in normal document flow to prevent header overlap. */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
          <div className="relative inline-flex shrink-0">
            <div className="h-24 w-24 overflow-hidden rounded-full border border-border bg-card sm:h-28 sm:w-28">
              {profile?.avatar_url ? (
                <img src={profile.avatar_url} alt={profile.full_name || "Profile photo"} className="h-full w-full object-cover" />
              ) : (
                <div className="flex h-full w-full items-center justify-center text-2xl font-semibold text-text-secondary">
                  {profile?.full_name?.[0]?.toUpperCase() ?? "?"}
                </div>
              )}
            </div>
            {isVerifiedGovernmentOfficial && (
              <span
                role="img"
                aria-label="Verified government official"
                title="Verified government official"
                className="absolute bottom-0 right-0 z-10 grid h-7 w-7 place-items-center rounded-full border-[3px] border-background bg-success text-white shadow-sm"
              >
                <ShieldCheck className="h-4 w-4" strokeWidth={2.5} />
              </span>
            )}
          </div>

          <div className="min-w-0 flex-1 pt-1 sm:pt-4">
            <div className="flex min-w-0 flex-col gap-4 md:flex-row md:items-start md:justify-between">
              <div className="min-w-0">
                <h1 className="break-words text-lg font-semibold leading-tight text-text-primary sm:text-xl">
                  {profile?.full_name || "Your Name"}
                </h1>
                <p className="mt-1 break-all text-sm text-text-secondary">@{profile?.username || "username"}</p>
                {organization && (
                  <div className="mt-3">
                    <span className="inline-flex max-w-full items-center gap-1.5 rounded-full bg-success/10 px-2.5 py-1 text-xs font-semibold text-success">
                      <ShieldCheck className="h-3.5 w-3.5 shrink-0" /> Verified {organization.organization_type.replaceAll("_", " ")}
                    </span>
                    <p className="mt-1 break-words text-xs text-text-secondary">{organization.display_name} · {organization.designation}</p>
                  </div>
                )}
                {isVerifiedGovernmentOfficial ? (
                  <div className="mt-3 space-y-1.5">
                    <span className="inline-flex max-w-full items-center gap-1.5 rounded-full bg-success/10 px-2.5 py-1 text-xs font-semibold text-success">
                      <ShieldCheck className="h-3.5 w-3.5 shrink-0" /> Verified Government Official
                    </span>
                    {governmentProfile.departments?.map((department) => (
                      <p key={department.id} className="break-words text-xs text-text-secondary">
                        {department.name}{department.jurisdiction ? " · " + department.jurisdiction : ""}
                      </p>
                    ))}
                  </div>
                ) : profile?.occupation && profile.occupation !== "government_official" ? (
                  <p className="mt-2 text-xs text-text-muted">Occupation: {profile.occupation.replaceAll("_", " ")}</p>
                ) : null}
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                {canRequestOrganizationVerification && (
                  <button onClick={() => navigate("/dashboard/organization-verification")} className="rounded-md border border-border px-4 py-2 text-sm font-medium text-text-secondary transition-colors hover:bg-secondary">Organization verification</button>
                )}
                {organization && <button onClick={() => navigate("/dashboard/organization-forms")} className="rounded-md border border-border px-4 py-2 text-sm font-medium text-text-secondary transition-colors hover:bg-secondary">Organization forms</button>}
                <button onClick={() => navigate("/dashboard/edit-profile")} className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-primary-light">
                  Edit Profile
                </button>
                <button type="button" className="rounded-md border border-border px-4 py-2 text-sm font-medium text-text-secondary transition-colors hover:bg-secondary">
                  Share
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Stats */}
        <div className="flex items-center gap-8 mt-6 px-1">
          {stats.map(({ label, value }) => (
            <div key={label} className="flex flex-col items-center sm:items-start">
              <span className="text-base font-semibold text-text-primary">{value}</span>
              <span className="text-xs text-text-secondary">{label}</span>
            </div>
          ))}
        </div>

        {/* Bio */}
        <div className="mt-5 px-1">
          <p className="text-sm text-text-primary leading-relaxed">
            {profile?.bio || "No bio added yet."}
          </p>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-2 text-sm text-text-secondary">
            {profile?.city && (
              <span className="flex items-center gap-1">
                <MapPin className="w-3.5 h-3.5" />
                {profile.city}
                {profile.state ? `, ${profile.state}` : ""}
              </span>
            )}
            <span className="flex items-center gap-1">
              <LinkIcon className="w-3.5 h-3.5" />
              resolvenet.org/{profile?.username || "profile"}
            </span>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex items-center justify-center gap-8 mt-8 border-t border-border">
          {profileTabs.map(({ key, label, icon }) => (
            <button
              key={key}
              onClick={() => setActiveTab(key)}
              className={`flex items-center gap-1.5 py-3 border-t-2 -mt-px text-xs sm:text-sm font-medium transition-colors ${
                activeTab === key
                  ? "border-primary text-text-primary"
                  : "border-transparent text-text-muted hover:text-text-secondary"
              }`}
            >
              {React.createElement(icon, { className: "w-4 h-4", strokeWidth: 1.5 })}
              <span className="hidden sm:inline">{label}</span>
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="pb-12">
          {error && (
            <p className="text-sm text-error text-center py-6">{error}</p>
          )}

          {/* Badges are intentionally not shown on verified government profiles. */}
          {!isVerifiedGovernmentOfficial && !error && activeTab === "badges" && (
            <div className="flex flex-wrap gap-3 pt-6">
              {badgeDefs.map(({ key, label, tone }) => (
                <span
                  key={key}
                  className={`flex items-center gap-1.5 text-xs font-medium rounded-full px-3 py-1.5 ${toneClasses[tone]}`}
                >
                  <Award className="w-3.5 h-3.5" />
                  {label}
                </span>
              ))}
            </div>
          )}

          {isVerifiedGovernmentOfficial && activeTab === "tagged" && (
            <div className="pt-4">
              <GovernmentPostGrid items={governmentProfile.tagged_posts || []} mode="tagged" />
            </div>
          )}

          {isVerifiedGovernmentOfficial && activeTab === "collaborations" && (
            <div className="pt-4">
              <GovernmentPostGrid items={governmentProfile.collaborations || []} mode="collaborations" />
            </div>
          )}

          {/* Reports / Saved grid */}
          {!error && showGrid && (
            <>
              {isLoading ? (
                <div className="grid grid-cols-3 gap-1 sm:gap-2 pt-4">
                  {Array.from({ length: 9 }).map((_, i) => (
                    <div
                      key={i}
                      className="aspect-square bg-card border border-border rounded-sm sm:rounded-md animate-pulse"
                    />
                  ))}
                </div>
              ) : activeItems.length === 0 ? (
                <div className="flex flex-col items-center gap-2 py-16 text-text-muted">
                  <Inbox className="w-8 h-8" strokeWidth={1.5} />
                  <p className="text-sm">
                    {activeTab === "reports" ? "No reports yet." : "Nothing saved yet."}
                  </p>
                </div>
              ) : (
                <div className="grid grid-cols-3 gap-1 sm:gap-2 pt-4">
                  {activeItems.map((item) => (
                    <div
                      key={item.id}
                      className="aspect-square bg-card border border-border rounded-sm sm:rounded-md overflow-hidden flex items-center justify-center"
                    >
                      {item.media?.[0]?.image_url ? (
                        <img
                          src={item.media[0].image_url}
                          alt={item.media[0].alt_text || item.caption}
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <ImageIcon className="w-6 h-6 text-text-muted" strokeWidth={1.5} />
                      )}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default Profile;