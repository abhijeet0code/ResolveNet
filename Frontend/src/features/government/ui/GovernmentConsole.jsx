import React, { useCallback, useEffect, useRef, useState } from "react";
import { useSelector } from "react-redux";
import { BadgeCheck, Building2, CheckCircle2, Clock3, FileText, ShieldCheck, XCircle, ExternalLink } from "lucide-react";
import axiosInstance from "../../../config/axiosInstance";

const cardClass = "bg-surface border border-border rounded-xl p-5";
const inputClass = "w-full bg-surface border border-border rounded-lg px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent";
const labelClass = "block text-sm font-medium text-text-secondary mb-1.5";
const initialGovernmentForm = { applicant_name: "", department_name: "", official_email: "", phone: "", designation: "", office_address: "", district: "", state: "", jurisdiction: "", reason: "" };

function Metric({ label, value, icon: Icon }) {
  return <div className={cardClass}><div className="flex items-center justify-between text-text-secondary"><span className="text-sm">{label}</span><Icon size={18}/></div><p className="text-2xl font-semibold text-text-primary mt-3">{value ?? "—"}</p></div>;
}

export default function GovernmentConsole() {
  const user = useSelector((state) => state.auth.user);
  const [sessionUser, setSessionUser] = useState(null);
  const [authResolved, setAuthResolved] = useState(false);
  const effectiveUser = sessionUser || user;
  const isSuperAdmin = Boolean(effectiveUser?.can_review_government_requests);
  const isOtherSuperuser = Boolean(effectiveUser?.is_superuser && !isSuperAdmin);
  const isOfficial = effectiveUser?.profile?.role === "official";
  const isGovernmentApplicant =
    effectiveUser?.profile?.occupation === "government_official" && !isOfficial;
  const [requests, setRequests] = useState([]);
  const [application, setApplication] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [inbox, setInbox] = useState([]);
  const formRef = useRef(null);
  const [form, setForm] = useState(initialGovernmentForm);
  const [document, setDocument] = useState(null);
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [reviewNotes, setReviewNotes] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    if (typeof user?.can_review_government_requests === "boolean") {
      setSessionUser(user);
      setAuthResolved(true);
      return () => { active = false; };
    }
    axiosInstance.get("/api/auth/me/")
      .then(({ data }) => { if (active) setSessionUser(data); })
      .catch(() => { if (active) setSessionUser(user || null); })
      .finally(() => { if (active) setAuthResolved(true); });
    return () => { active = false; };
  }, [user?.id, user?.can_review_government_requests]);

  const load = useCallback(async (silent = false) => {
    if (!authResolved) return;
    if (!silent) setLoading(true);
    try {
      if (isSuperAdmin) {
        // Pending-only avoids signing documents for every historical request.
        const res = await axiosInstance.get("/api/government/admin/verification-requests/?status=pending");
        setRequests(Array.isArray(res.data) ? res.data : []);
      } else if (isGovernmentApplicant) {
        const res = await axiosInstance.get("/api/government/my-application/");
        setApplication(res.data);
        if (res.data.latest_application) setForm((current) => ({ ...current, ...res.data.latest_application }));
      } else if (isOfficial) {
        const [stats, complaints] = await Promise.all([
          axiosInstance.get("/api/government/dashboard/"),
          axiosInstance.get("/api/government/inbox/"),
        ]);
        setDashboard(stats.data);
        setInbox(complaints.data);
      }
    } catch (error) {
      setNotice(error.response?.data?.detail || "Unable to load government information. Please sign in again.");
    } finally {
      setLoading(false);
    }
  }, [authResolved, isSuperAdmin, isOfficial, isGovernmentApplicant]);

  useEffect(() => {
    if (!authResolved) return undefined;
    load();
    if (!isSuperAdmin) return undefined;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") load(true);
    }, 10000);
    const onFocus = () => load(true);
    window.addEventListener("focus", onFocus);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [load, authResolved, isSuperAdmin]);

  const submitApplication = async (event) => {
    event.preventDefault();
    if (!document) {
      setNotice("Upload the signed authorisation document before submitting.");
      return;
    }
    const data = new FormData();
    Object.entries(form).forEach(([key, value]) => data.append(key, value));
    data.append("supporting_document", document);
    setSubmitting(true);
    setNotice("");
    try {
      const submitted = await axiosInstance.post("/api/government/apply/", data, { headers: { "Content-Type": "multipart/form-data" } });
      setNotice(`Government verification attempt ${submitted.data.attempt_number}/5 submitted. You can submit corrections while attempts remain.`);
      setForm(initialGovernmentForm);
      setDocument(null);
      formRef.current?.reset();

      const latest = await axiosInstance.get("/api/government/my-application/");
      setApplication(latest.data);
    } catch (error) {
      const payload = error.response?.data;
      setNotice(payload?.detail || payload?.supporting_document?.[0] || payload?.department_name?.[0] || "Unable to submit the request. Check the details and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const decide = async (id, decision) => {
    setBusyId(id);
    setNotice("");
    try {
      const { data } = await axiosInstance.post(`/api/government/admin/verification-requests/${id}/${decision}/`, {
        review_note: reviewNotes[id]?.trim() || (decision === "approve" ? "Authorisation document reviewed and affiliation verified." : "Unable to verify the submitted government affiliation."),
      });
      setRequests((current) => current.filter((item) => item.id !== id));
      setReviewNotes((current) => {
        const next = { ...current };
        delete next[id];
        return next;
      });
      setNotice(`Application ${data.status === "approved" ? "approved" : "rejected"} successfully.`);
    } catch (error) {
      setNotice(error.response?.data?.detail || "The decision could not be saved.");
      load(true);
    } finally {
      setBusyId(null);
    }
  };

  const updateStatus = async (assignment, nextStatus) => {
    try {
      const res = await axiosInstance.patch(`/api/government/assignments/${assignment.id}/status/`, { status: nextStatus });
      setInbox((items) => items.map((item) => item.id === assignment.id ? res.data : item));
      setNotice("Complaint status updated.");
    } catch (error) {
      setNotice(error.response?.data?.detail || "You do not have permission to update this complaint.");
    }
  };

  if (loading) return <div className="p-6 text-sm text-text-secondary">Loading government workspace…</div>;

  return (
    <section className="min-h-full bg-background p-4 sm:p-6 lg:p-8">
      <div className="max-w-6xl mx-auto space-y-6">
        <header className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div><div className="flex items-center gap-2 text-text-primary"><Building2 size={22}/><h1 className="text-xl font-semibold">Government Workspace</h1></div><p className="text-sm text-text-secondary mt-1">Department verification and public-service coordination</p></div>
          {isSuperAdmin && <span className="inline-flex items-center gap-1.5 rounded-full bg-primary text-white px-3 py-1 text-xs font-medium"><ShieldCheck size={14}/> Designated Super Admin</span>}
          {isOfficial && <span className="inline-flex items-center gap-1.5 rounded-full bg-secondary text-text-primary px-3 py-1 text-xs font-medium"><BadgeCheck size={14}/> Verified Official</span>}
        </header>

        {notice && <div role="status" className="rounded-lg border border-border bg-surface px-4 py-3 text-sm text-text-secondary">{notice}</div>}

        {isOtherSuperuser ? (
          <div className={cardClass}>
            <h2 className="font-semibold text-text-primary">Government verification access is restricted</h2>
            <p className="text-sm text-text-secondary mt-2">This account is a Django superuser, but it is not the single administrator configured to review government applications. Sign in with the designated ResolveNet Super Admin account.</p>
          </div>
        ) : isSuperAdmin ? (
          <div className="space-y-4">
            <div><h2 className="text-base font-semibold text-text-primary">Pending government verification requests</h2><p className="text-sm text-text-secondary mt-1">Review the applicant's identity, official contact details and signed authorisation document before approving access.</p></div>
            {requests.length === 0 ? <div className={cardClass}><p className="text-sm text-text-secondary">There are no government verification applications.</p></div> : requests.map((item) => (
              <article key={item.id} className={cardClass}>
                <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-5">
                  <div className="space-y-2 min-w-0">
                    <h3 className="font-semibold text-text-primary">{item.department_name}</h3>
                    <p className="text-xs text-text-muted">Attempt {item.attempt_number}/5 · {item.status}{item.reviewed_by ? ` · reviewed by ${item.reviewed_by}` : ""}</p>
                    {item.review_note && <p className="text-xs text-text-secondary">Reviewer note: {item.review_note}</p>}
                    <p className="text-sm text-text-primary">{item.applicant_name} · {item.designation}</p>
                    <p className="text-xs text-text-muted">ResolveNet account: {item.email}</p>
                    <dl className="grid sm:grid-cols-2 gap-x-6 gap-y-2 text-sm"><div><dt className="text-text-muted">Official email</dt><dd className="text-text-secondary">{item.official_email}</dd></div><div><dt className="text-text-muted">Contact number</dt><dd className="text-text-secondary">{item.phone}</dd></div><div><dt className="text-text-muted">Office address</dt><dd className="text-text-secondary">{item.office_address}</dd></div><div><dt className="text-text-muted">District / State</dt><dd className="text-text-secondary">{item.district}, {item.state}</dd></div><div><dt className="text-text-muted">Jurisdiction</dt><dd className="text-text-secondary">{item.jurisdiction || "Not provided"}</dd></div><div><dt className="text-text-muted">Submitted</dt><dd className="text-text-secondary">{new Date(item.created_at).toLocaleString()}</dd></div></dl>
                    {item.reason && <p className="text-sm text-text-secondary">{item.reason}</p>}
                    {item.document_url ? <a href={item.document_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 text-sm font-medium text-primary underline underline-offset-4">View authorisation document <ExternalLink size={14}/></a> : <p className="text-sm text-error">Document link unavailable. Check private storage configuration.</p>}
                  </div>
                  {item.status === "pending" && <div className="space-y-2 shrink-0 lg:w-64">
                    <textarea rows={3} maxLength={500} value={reviewNotes[item.id] || ""} onChange={(event) => setReviewNotes((current) => ({ ...current, [item.id]: event.target.value }))} placeholder="Reviewer note or required corrections…" className={inputClass + " min-w-56"}/>
                    <div className="flex flex-wrap gap-2">
                    <button disabled={busyId === item.id || !item.document_url} onClick={() => decide(item.id, "approve")} className="inline-flex items-center gap-1.5 rounded-lg bg-primary text-white px-4 py-2 text-sm disabled:opacity-50"><CheckCircle2 size={15}/> Approve</button>
                    <button disabled={busyId === item.id} onClick={() => decide(item.id, "reject")} className="inline-flex items-center gap-1.5 rounded-lg border border-border text-text-primary px-4 py-2 text-sm disabled:opacity-50"><XCircle size={15}/> Reject</button>
                    </div>
                  </div>}
                </div>
              </article>
            ))}
          </div>
        ) : isOfficial ? (
          <div className="space-y-6">
            <div className="grid grid-cols-2 xl:grid-cols-4 gap-3"><Metric label="Registered" value={dashboard?.total} icon={FileText}/><Metric label="Under review" value={dashboard?.under_review} icon={Clock3}/><Metric label="In progress" value={dashboard?.in_progress} icon={Clock3}/><Metric label="Completed" value={dashboard?.completed} icon={CheckCircle2}/></div>
            <div className="space-y-3"><h2 className="font-semibold text-text-primary">Department complaint inbox</h2>{inbox.length === 0 ? <div className={cardClass}><p className="text-sm text-text-secondary">No complaints have been assigned to your department yet.</p></div> : inbox.map((item) => <article key={item.id} className={cardClass}><div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3"><div className="min-w-0"><p className="text-xs text-text-muted">{item.department_name}{item.department_jurisdiction ? " · " + item.department_jurisdiction : ""} · {item.status.replaceAll("_", " ")}</p><h3 className="font-medium text-text-primary mt-1">{item.post_caption}</h3><p className="text-xs text-text-muted mt-1">Complaint ID: {item.post}</p></div><select aria-label="Update complaint status" value={item.status} onChange={(e) => updateStatus(item, e.target.value)} className={inputClass + " sm:max-w-48"}>{["registered", "under_review", "in_progress", "completed", "ignored", "rejected"].map((value) => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select></div></article>)}</div>
          </div>
        ) : isGovernmentApplicant ? (
          <div className="max-w-2xl">
            <div className={cardClass + " mb-4"}><div className="flex items-center gap-2 text-text-primary"><ShieldCheck size={20}/><h2 className="font-semibold">Government account verification</h2></div><p className="text-sm text-text-secondary mt-2">Enter your department exactly as it appears on the authorisation letter. A department is added to ResolveNet only after a Super Admin approves an application. Approval grants access to the department workspace; it does not grant Super Admin privileges.</p></div>
            {application?.history?.length > 0 && <div className={cardClass + " mb-4 space-y-3"}>
              <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold text-text-primary">Submission history</h3><span className="text-xs text-text-secondary">{application.attempt_count}/5 attempts used · {application.attempts_remaining} remaining</span></div>
              {application.history.map((item, index) => <div key={item.id} className="border-t border-border pt-3 text-sm"><p className="font-medium text-text-primary">Attempt {application.attempt_count - index}: {item.department_name} · {item.status}</p><p className="text-xs text-text-muted">{new Date(item.created_at).toLocaleString()}</p>{item.review_note && <p className="mt-1 text-xs text-text-secondary">Reviewer note: {item.review_note}</p>}</div>)}
              <p className="text-xs text-text-muted">Submit a corrected application if details need changes. Earlier pending attempts remain in the review history.</p>
            </div>}
            {application?.verified || application?.attempts_remaining === 0 ? <div className={cardClass}><h3 className="font-semibold text-text-primary">No further applications available</h3><p className="mt-2 text-sm text-text-secondary">{application?.verified ? "This account is already verified." : "You have used all five attempts."}</p></div> : <form ref={formRef} onSubmit={submitApplication} className={cardClass + " space-y-4"}>
              <div><label className={labelClass}>Full name (as on authorisation)</label><input required maxLength={120} className={inputClass} value={form.applicant_name} onChange={(e) => setForm({...form, applicant_name:e.target.value})} placeholder="Your full legal name"/></div>
              <div><label className={labelClass}>Department / Government organisation</label><input required maxLength={180} className={inputClass} value={form.department_name} onChange={(e) => setForm({...form, department_name:e.target.value})} placeholder="Enter the full official department name"/></div>
              <div><label className={labelClass}>Your designation</label><input required maxLength={150} className={inputClass} value={form.designation} onChange={(e) => setForm({...form, designation:e.target.value})} placeholder="e.g. Municipal Engineer"/></div>
              <div className="grid sm:grid-cols-2 gap-4"><div><label className={labelClass}>Official email</label><input required type="email" className={inputClass} value={form.official_email} onChange={(e) => setForm({...form, official_email:e.target.value})} placeholder="name@department.gov.in"/></div><div><label className={labelClass}>Contact number</label><input required type="tel" maxLength={20} className={inputClass} value={form.phone} onChange={(e) => setForm({...form, phone:e.target.value})} placeholder="+91 98765 43210"/></div></div>
              <div><label className={labelClass}>Office address</label><input required maxLength={250} className={inputClass} value={form.office_address} onChange={(e) => setForm({...form, office_address:e.target.value})} placeholder="Official office building, street and locality"/></div>
              <div className="grid sm:grid-cols-2 gap-4"><div><label className={labelClass}>District</label><input required maxLength={100} className={inputClass} value={form.district} onChange={(e) => setForm({...form, district:e.target.value})} placeholder="District"/></div><div><label className={labelClass}>State</label><input required maxLength={100} className={inputClass} value={form.state} onChange={(e) => setForm({...form, state:e.target.value})} placeholder="State"/></div></div>
              <div><label className={labelClass}>Jurisdiction (if different)</label><input className={inputClass} value={form.jurisdiction} onChange={(e) => setForm({...form, jurisdiction:e.target.value})} placeholder="Area, ward, block or region"/></div>
              <div><label className={labelClass}>Official responsibilities and reason for access</label><textarea required minLength={30} maxLength={2000} rows={4} className={inputClass} value={form.reason} onChange={(e) => setForm({...form, reason:e.target.value})} placeholder="Explain your role, responsibilities and why you need to manage complaints for this department (minimum 30 characters)"/></div>
              <div><label className={labelClass}>Authorisation document</label><input required type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(e) => setDocument(e.target.files?.[0] || null)} className={inputClass + " file:mr-3 file:rounded-md file:border-0 file:bg-secondary file:px-3 file:py-2 file:text-sm"}/><p className="text-xs text-text-muted mt-1">Upload the signed permission letter from your department head (PDF, JPG or PNG; maximum 5 MB). It is stored privately and visible only to Super Admin reviewers.</p>{document && <p className="text-xs text-text-secondary mt-1">Selected: {document.name}</p>}</div>
              <button type="submit" disabled={submitting} className="rounded-lg bg-primary text-white px-5 py-2.5 text-sm font-medium hover:opacity-90 disabled:opacity-60">{submitting ? "Submitting…" : "Submit for verification"}</button>
            </form>}
          </div>
        ) : (
          <div className={cardClass}>
            <h2 className="font-semibold text-text-primary">Government workspace unavailable</h2>
            <p className="text-sm text-text-secondary mt-2">
              This section is available to designated ResolveNet Super Admins, verified government officials,
              and users whose profile occupation is set to Government Official. Students and other professionals
              do not need to submit a government verification application.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
