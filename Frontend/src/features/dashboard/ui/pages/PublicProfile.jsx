import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Building2, MapPin, ShieldCheck, UserRound } from "lucide-react";
import axiosInstance from "../../../../config/axiosInstance";
import GovernmentPostGrid from "../components/GovernmentPostGrid";

export default function PublicProfile() {
  const { userId } = useParams();
  const [profile, setProfile] = useState(null);
  const [organizations, setOrganizations] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    axiosInstance.get(`/api/auth/profiles/${userId}/`)
      .then((response) => { if (active) setProfile(response.data); })
      .catch((requestError) => { if (active) setError(requestError.response?.data?.detail || "This profile is unavailable."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [userId]);

  useEffect(() => {
    let active = true;
    axiosInstance.get(`/api/organizations/profiles/${userId}/`)
      .then((response) => { if (active) setOrganizations(response.data || []); })
      .catch(() => { if (active) setOrganizations([]); });
    return () => { active = false; };
  }, [userId]);

  if (loading) return <div className="max-w-3xl mx-auto p-6 text-sm text-text-secondary">Loading profile…</div>;
  if (error || !profile) return <div className="max-w-3xl mx-auto p-6"><p className="text-sm text-text-secondary">{error || "Profile not found."}</p><Link to="/dashboard" className="inline-flex items-center gap-2 mt-4 text-sm text-primary"><ArrowLeft size={16}/> Back to feed</Link></div>;

  return (
    <main className="max-w-3xl mx-auto px-4 py-8">
      <Link to="/dashboard" className="inline-flex items-center gap-2 text-sm text-text-secondary hover:text-text-primary mb-6"><ArrowLeft size={16}/> Back</Link>
      <section className="bg-surface border border-border rounded-2xl p-6 sm:p-8">
        <div className="flex items-start gap-4">
          <div className="relative inline-flex shrink-0">
            <div className="w-20 h-20 rounded-full overflow-hidden border border-border bg-card flex items-center justify-center">
              {profile.avatar_url ? <img src={profile.avatar_url} alt="" className="w-full h-full object-cover"/> : <UserRound size={30} className="text-text-muted"/>}
            </div>
            {profile.is_government_official === true && (
              <span
                role="img"
                aria-label="Verified government official"
                title="Verified government official"
                className="absolute bottom-0 right-0 z-10 grid h-6 w-6 place-items-center rounded-full border-[3px] border-surface bg-success text-white shadow-sm"
              >
                <ShieldCheck size={13} strokeWidth={2.5}/>
              </span>
            )}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2"><h1 className="text-xl font-semibold text-text-primary">{profile.full_name || profile.username}</h1>{profile.is_government_official && <span className="inline-flex items-center gap-1 rounded-full bg-secondary px-2.5 py-1 text-xs text-text-primary"><ShieldCheck size={13}/> Verified government official</span>}</div>
            <p className="text-sm text-text-muted mt-1">@{profile.username}</p>
            {(profile.city || profile.state) && <p className="text-sm text-text-secondary flex items-center gap-1 mt-2"><MapPin size={14}/>{[profile.city, profile.state].filter(Boolean).join(", ")}</p>}
          </div>
        </div>
        {organizations.length > 0 && (
          <div className="mt-6 border-t border-border pt-5">
            <h2 className="mb-3 text-sm font-semibold text-text-primary">Verified organization affiliation</h2>
            <div className="space-y-2">
              {organizations.map((item) => (
                <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-card px-4 py-3">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 text-sm font-medium text-text-primary"><Building2 size={15} className="text-success"/>{item.display_name}<span className="rounded-full bg-success/10 px-2 py-0.5 text-xs font-medium text-success">Verified {item.organization_type}</span></p>
                    <p className="mt-1 text-xs text-text-muted">{item.designation}{item.city ? " · " + item.city : ""}{item.state ? ", " + item.state : ""}</p>
                  </div>
                  <Link to="/forms" className="shrink-0 rounded-lg border border-border px-3 py-2 text-xs font-medium text-text-secondary hover:bg-secondary">View forms</Link>
                </div>
              ))}
            </div>
          </div>
        )}
        {profile.bio && <p className="text-sm leading-6 text-text-secondary mt-6 whitespace-pre-wrap">{profile.bio}</p>}
        {profile.departments?.length > 0 && <div className="mt-6 border-t border-border pt-5"><h2 className="text-sm font-semibold text-text-primary mb-3">Verified department affiliation</h2><div className="space-y-2">{profile.departments.map((department, index) => <div key={index} className="rounded-lg bg-card border border-border px-4 py-3"><p className="text-sm font-medium text-text-primary">{department.name}</p><p className="text-xs text-text-muted mt-1">{department.jurisdiction || department.designation}</p></div>)}</div></div>}
        {profile.is_government_official && (
          <div className="mt-7 space-y-7 border-t border-border pt-6">
            <section>
              <h2 className="mb-3 text-sm font-semibold text-text-primary">Tagged complaints</h2>
              <GovernmentPostGrid items={profile.tagged_posts || []} mode="tagged" />
            </section>
            <section>
              <h2 className="mb-3 text-sm font-semibold text-text-primary">Government collaborations</h2>
              <GovernmentPostGrid items={profile.collaborations || []} mode="collaborations" />
            </section>
          </div>
        )}
        <p className="text-xs text-text-muted mt-6">Public profile · Details are read-only</p>
      </section>
    </main>
  );
}
