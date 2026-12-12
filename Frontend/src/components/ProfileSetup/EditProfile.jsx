import React, { useEffect, useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { useNavigate } from "react-router-dom";
import { Camera, ChevronLeft, UserRound } from "lucide-react";
import axiosInstance from "../../config/axiosInstance";
import { loggedUser } from "../../features/auth/state/authAction";

const occupations = [
  ["citizen", "Citizen"], ["student", "Student"],
  ["government_official", "Government Official"], ["working_professional", "Working Professional"], ["private_sector", "Private Sector"],
  ["self_employed", "Self-employed"], ["other", "Other"],
];
const governmentFields = [
  ["applicant_name", "Full name as shown on your official authorisation", "Enter your full legal name", "text", 120],
  ["department_name", "Department / Government organisation", "Enter the full official department name", "text", 180],
  ["designation", "Official designation", "e.g. Municipal Engineer", "text", 150],
  ["official_email", "Official email address", "name@department.gov.in", "email", 254],
  ["official_phone", "Official contact number", "+91 98765 43210", "text", 20],
  ["office_address", "Official office address", "Building, street, locality and office address", "text", 250, true],
  ["district", "District", "Enter district", "text", 100],
  ["office_state", "State", "Enter state", "text", 100],
  ["jurisdiction", "Jurisdiction / area of responsibility", "Ward, block, tehsil, district or region", "text", 180, true],
];
const inputClass = "w-full rounded-xl border border-border bg-card px-4 py-3 text-sm text-text-primary placeholder:text-text-muted outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/10";
const labelClass = "mb-2 block text-sm font-medium text-text-primary";
const blankProfile = { full_name:"", username:"", phone:"", city:"", state:"", occupation:"citizen", bio:"" };
const messageFrom = (error) => {
  const data = error.response?.data;
  if (!data) return error.message || "Something went wrong. Please try again.";
  if (data.detail) return data.detail;
  if (data.message) return data.message;
  const first = Object.values(data)[0];
  return Array.isArray(first) ? first[0] : String(first || "Please check your details.");
};

export default function EditProfile() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const account = useSelector((state) => state.auth?.user);
  const photoInput = useRef(null);
  const [profile, setProfile] = useState(blankProfile);
  const [avatarUrl, setAvatarUrl] = useState("");
  const [avatarFile, setAvatarFile] = useState(null);
  const [avatarPreview, setAvatarPreview] = useState("");
  const [govStatus, setGovStatus] = useState("not_submitted");
  const [gov, setGov] = useState({
    applicant_name:"", department_name:"", designation:"", official_email:"",
    official_phone:"", office_address:"", district:"", office_state:"", jurisdiction:"", reason:"",
  });
  const [document, setDocument] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const { data } = await axiosInstance.get("/api/auth/profile/");
        if (!active) return;
        setProfile({
          full_name:data.full_name || "", username:data.username || "", phone:data.phone || "",
          city:data.city || "", state:data.state || "", occupation:data.occupation || "citizen", bio:data.bio || "",
        });
        setAvatarUrl(data.avatar_url || "");
        setGov((old) => ({ ...old, applicant_name:data.full_name || "" }));
        try {
          const status = await axiosInstance.get("/api/government/my-application/");
          if (active) setGovStatus(status.data.status || "not_submitted");
        } catch {
          if (active) setGovStatus("unknown");
        }
      } catch (err) {
        if (active) setError(messageFrom(err));
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!avatarPreview) return undefined;
    return () => URL.revokeObjectURL(avatarPreview);
  }, [avatarPreview]);

  const setProfileField = (e) => setProfile((p) => ({ ...p, [e.target.name]:e.target.value }));
  const setGovField = (e) => setGov((p) => ({ ...p, [e.target.name]:e.target.value }));
  const choosePhoto = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.type.startsWith("image/") || file.size > 5*1024*1024) {
      setError("Choose an image file smaller than 5 MB.");
      return;
    }
    setError(""); setAvatarFile(file); setAvatarPreview(URL.createObjectURL(file));
  };

  const submit = async (e) => {
    e.preventDefault(); setSaving(true); setError("");
    try {
      await axiosInstance.patch("/api/auth/profile/", profile);
      if (avatarFile) {
        const data = new FormData(); data.append("image", avatarFile);
        await axiosInstance.post("/api/auth/profile/avatar/", data, { headers:{"Content-Type":"multipart/form-data"} });
      }
      let requestSent = false;
      if (profile.occupation === "government_official" && !["pending","approved"].includes(govStatus)) {
        if (!document) throw new Error("Upload your signed department authorisation document.");
        if (document.size > 5*1024*1024) throw new Error("The authorisation document must be 5 MB or smaller.");
        if (!["application/pdf","image/jpeg","image/png"].includes(document.type)) throw new Error("Only PDF, JPG or PNG documents are accepted.");
        if (gov.reason.trim().length < 30) throw new Error("Explain your official responsibilities in at least 30 characters.");
        const form = new FormData();
        governmentFields.forEach(([name]) => {
          const apiName = name === "official_phone" ? "phone" : name === "office_state" ? "state" : name;
          form.append(apiName, gov[name] || "");
        });
        form.append("reason", gov.reason); form.append("supporting_document", document);
        await axiosInstance.post("/api/government/apply/", form, { headers:{"Content-Type":"multipart/form-data"} });
        requestSent = true;
      }
      await dispatch(loggedUser());
      navigate("/dashboard/profile", { state:{ notice:requestSent
        ? "Your profile has been saved and your government verification request has been submitted for review."
        : "Your profile changes have been saved." } });
    } catch (err) { setError(messageFrom(err)); }
    finally { setSaving(false); }
  };

  const isGov = profile.occupation === "government_official";
  const requestExists = ["pending","approved"].includes(govStatus);

  if (loading) return <div className="min-h-full bg-background px-4 py-12"><div className="mx-auto max-w-3xl animate-pulse space-y-5"><div className="h-8 w-40 rounded bg-card"/><div className="h-28 rounded-2xl bg-card"/><div className="h-16 rounded-xl bg-card"/><div className="h-32 rounded-xl bg-card"/></div></div>;

  return (
    <div className="min-h-full bg-background px-4 py-8 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <div className="mb-7 flex items-center gap-3">
          <button type="button" onClick={() => navigate("/dashboard/profile")} className="rounded-full p-2 text-text-secondary hover:bg-card" aria-label="Back to profile"><ChevronLeft className="h-5 w-5"/></button>
          <h1 className="text-2xl font-semibold tracking-tight text-text-primary">Edit profile</h1>
        </div>
        <form onSubmit={submit} className="space-y-5">
          <section className="flex flex-col gap-4 rounded-2xl border border-border bg-surface p-5 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex min-w-0 items-center gap-4">
              <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-full border border-border bg-card">
                {avatarPreview || avatarUrl ? <img src={avatarPreview || avatarUrl} alt="Profile" className="h-full w-full object-cover"/> : <UserRound className="h-7 w-7 text-text-muted"/>}
              </div>
              <div className="min-w-0"><p className="truncate font-semibold text-text-primary">@{profile.username || "username"}</p><p className="truncate text-sm text-text-secondary">{profile.full_name || account?.email}</p></div>
            </div>
            <button type="button" onClick={() => photoInput.current?.click()} className="inline-flex items-center justify-center gap-2 self-start rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-white hover:bg-primary-light sm:self-auto"><Camera className="h-4 w-4"/>Change photo</button>
            <input ref={photoInput} type="file" accept="image/*" className="hidden" onChange={choosePhoto}/>
          </section>

          <section className="space-y-4">
            {[
              ["full_name","Name"],["username","Username"],["phone","Phone"],
              ["city","City"],["state","State"],
            ].map(([name,label]) => (
              <div key={name}><label className={labelClass} htmlFor={`profile-${name}`}>{label}</label><input id={`profile-${name}`} name={name} value={profile[name]} onChange={setProfileField} className={inputClass} maxLength={name==="full_name"||name==="username"?100:name==="phone"?15:50} required/></div>
            ))}
            <div>
              <label className={labelClass} htmlFor="profile-bio">Bio</label>
              <div className="rounded-xl border border-border bg-card px-4 py-3 focus-within:border-accent">
                <textarea id="profile-bio" name="bio" value={profile.bio} onChange={setProfileField} rows={4} maxLength={500} className="w-full resize-y bg-transparent text-sm text-text-primary outline-none placeholder:text-text-muted" placeholder="Write a little about yourself"/>
                <div className="mt-1 text-right text-xs text-text-muted">{profile.bio.length} / 500</div>
              </div>
            </div>
            <div><label className={labelClass} htmlFor="profile-occupation">Occupation</label><select id="profile-occupation" name="occupation" value={profile.occupation} onChange={setProfileField} className={inputClass}>{occupations.map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></div>
          </section>

          {isGov && <section className="space-y-5 rounded-2xl border border-border bg-surface p-5 sm:p-6">
            <div><p className="text-xs font-semibold uppercase tracking-wider text-accent">Additional verification</p><h2 className="mt-1 text-lg font-semibold text-text-primary">Government official details</h2><p className="mt-2 text-sm leading-6 text-text-secondary">Provide your official department details and authorisation document. Selecting this occupation does not grant government access; a ResolveNet Super Admin must approve your request.</p></div>
            {requestExists ? <div role="status" className="rounded-xl border border-border bg-card p-4"><p className="font-semibold text-text-primary">{govStatus==="approved"?"Government affiliation approved":"Verification request pending"}</p><p className="mt-1 text-sm text-text-secondary">{govStatus==="approved"?"Your government affiliation has already been verified. No new application is required.":"Your application is already in the Super Admin review queue. You do not need to submit it again."}</p></div> : <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {governmentFields.map(([name,label,placeholder,type,maxLength,wide]) => <div key={name} className={wide?"sm:col-span-2":""}><label className={labelClass} htmlFor={`gov-${name}`}>{label}<span className="text-error"> *</span></label><input id={`gov-${name}`} name={name} type={type} value={gov[name]} onChange={setGovField} placeholder={placeholder} maxLength={maxLength} required className={inputClass}/></div>)}
                <div className="sm:col-span-2"><label className={labelClass} htmlFor="gov-reason">Official responsibilities and reason for requesting access <span className="text-error">*</span></label><textarea id="gov-reason" name="reason" value={gov.reason} onChange={setGovField} rows={4} minLength={30} maxLength={2000} required placeholder="Describe your responsibilities, public services you handle, area of authority, and why you need to manage complaints on ResolveNet." className={inputClass+" resize-y"}/><p className="mt-1 text-xs text-text-muted">{gov.reason.length} / 2000 characters (minimum 30)</p></div>
                <div className="sm:col-span-2"><label className={labelClass} htmlFor="gov-document">Signed department authorisation document <span className="text-error">*</span></label><input id="gov-document" type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(e)=>setDocument(e.target.files?.[0]||null)} required className={inputClass+" file:mr-3 file:rounded-lg file:border-0 file:bg-secondary file:px-3 file:py-2 file:text-sm"}/><p className="mt-2 text-xs leading-5 text-text-muted">PDF, JPG or PNG only, maximum 5 MB. Stored privately and available only to designated Super Admin reviewers.</p></div>
              </div>
            </>}
          </section>}

          {error && <p role="alert" className="rounded-xl border border-error/30 bg-error/5 px-4 py-3 text-sm text-error">{error}</p>}
          <div className="flex flex-col-reverse gap-3 border-t border-border pt-5 sm:flex-row sm:justify-end">
            <button type="button" onClick={() => navigate("/dashboard/profile")} disabled={saving} className="rounded-xl border border-border px-6 py-3 text-sm font-semibold text-text-secondary hover:bg-card disabled:opacity-50">Cancel</button>
            <button type="submit" disabled={saving} className="rounded-xl bg-primary px-7 py-3 text-sm font-semibold text-white hover:bg-primary-light disabled:cursor-not-allowed disabled:opacity-60">{saving?"Saving changes...":"Save changes"}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
