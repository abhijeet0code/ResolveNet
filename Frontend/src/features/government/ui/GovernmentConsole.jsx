import React, { useEffect, useState } from "react";
import { useSelector } from "react-redux";
import { BadgeCheck, Building2, CheckCircle2, Clock3, FileText, ShieldCheck, XCircle } from "lucide-react";
import axiosInstance from "../../../config/axiosInstance";

const cardClass = "bg-surface border border-border rounded-xl p-4";
const inputClass = "w-full bg-surface border border-border rounded-lg px-3 py-2 text-sm text-text-primary outline-none focus:border-accent";

function Metric({ label, value, icon: Icon }) {
  return (
    <div className={cardClass}>
      <div className="flex items-center justify-between text-text-secondary">
        <span className="text-sm">{label}</span>
        <Icon size={18} />
      </div>
      <p className="text-2xl font-semibold text-text-primary mt-3">{value ?? "—"}</p>
    </div>
  );
}

export default function GovernmentConsole() {
  const user = useSelector((state) => state.auth.user);
  const isSuperAdmin = Boolean(user?.is_superuser);
  const isOfficial = user?.profile?.role === "official";
  const [departments, setDepartments] = useState([]);
  const [requests, setRequests] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [inbox, setInbox] = useState([]);
  const [form, setForm] = useState({ department: "", official_email: "", designation: "", jurisdiction: "", reason: "" });
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const deptRes = await axiosInstance.get("/api/government/departments/");
      setDepartments(deptRes.data);
      if (isSuperAdmin) {
        const res = await axiosInstance.get("/api/government/admin/verification-requests/?status=pending");
        setRequests(res.data);
      } else if (isOfficial) {
        const [stats, complaints] = await Promise.all([
          axiosInstance.get("/api/government/dashboard/"),
          axiosInstance.get("/api/government/inbox/"),
        ]);
        setDashboard(stats.data);
        setInbox(complaints.data);
      }
    } catch (error) {
      setNotice(error.response?.data?.detail || "Unable to load government information. Please sign in again or contact an administrator.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [isSuperAdmin, isOfficial]);

  const submitApplication = async (event) => {
    event.preventDefault();
    setNotice("");
    try {
      await axiosInstance.post("/api/government/apply/", form);
      setNotice("Your verification request has been submitted. Government access stays disabled until a ResolveNet Super Admin approves it.");
    } catch (error) {
      setNotice(error.response?.data?.detail || "Unable to submit the request. Check your details and try again.");
    }
  };

  const decide = async (id, decision) => {
    setBusyId(id);
    try {
      await axiosInstance.post(`/api/government/admin/verification-requests/${id}/${decision}/`, {
        review_note: decision === "approve" ? "Verified by ResolveNet Super Admin." : "Unable to verify the submitted government affiliation.",
      });
      setRequests((items) => items.filter((item) => item.id !== id));
      setNotice(`Request ${decision}d successfully.`);
    } catch (error) {
      setNotice(error.response?.data?.detail || "The decision could not be saved.");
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
          <div>
            <div className="flex items-center gap-2 text-text-primary">
              <Building2 size={22} className="text-primary" />
              <h1 className="text-xl font-semibold">Government Workspace</h1>
            </div>
            <p className="text-sm text-text-secondary mt-1">Verified departments. Accountable action. Cleaner communities.</p>
          </div>
          {isSuperAdmin && <span className="inline-flex items-center gap-1.5 rounded-full bg-primary text-white px-3 py-1 text-xs font-medium"><ShieldCheck size={14}/> Super Admin</span>}
          {isOfficial && <span className="inline-flex items-center gap-1.5 rounded-full bg-secondary text-text-primary px-3 py-1 text-xs font-medium"><BadgeCheck size={14}/> Verified Official</span>}
        </header>

        {notice && <div role="status" className="rounded-lg border border-border bg-surface px-4 py-3 text-sm text-text-secondary">{notice}</div>}

        {isSuperAdmin ? (
          <div className="space-y-4">
            <div>
              <h2 className="text-base font-semibold text-text-primary">Pending verification requests</h2>
              <p className="text-sm text-text-secondary mt-1">Only a Django Super Admin can approve government access.</p>
            </div>
            {requests.length === 0 ? <div className={cardClass}><p className="text-sm text-text-secondary">No pending requests.</p></div> : requests.map((item) => (
              <article key={item.id} className={cardClass}>
                <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
                  <div className="space-y-1 min-w-0">
                    <h3 className="font-semibold text-text-primary">{item.email}</h3>
                    <p className="text-sm text-text-secondary">{item.designation} · {item.department}</p>
                    <p className="text-xs text-text-muted">Official email: {item.official_email}</p>
                    <p className="text-xs text-text-muted">Jurisdiction: {item.jurisdiction || "Not provided"}</p>
                    {item.reason && <p className="text-sm text-text-secondary mt-2">{item.reason}</p>}
                    <p className="text-xs text-text-muted">Submitted {new Date(item.created_at).toLocaleString()}</p>
                  </div>
                  <div className="flex gap-2 shrink-0">
                    <button disabled={busyId === item.id} onClick={() => decide(item.id, "approve")} className="inline-flex items-center gap-1.5 rounded-full bg-primary text-white px-4 py-2 text-sm disabled:opacity-50"><CheckCircle2 size={15}/> Approve</button>
                    <button disabled={busyId === item.id} onClick={() => decide(item.id, "reject")} className="inline-flex items-center gap-1.5 rounded-full border border-border text-text-primary px-4 py-2 text-sm disabled:opacity-50"><XCircle size={15}/> Reject</button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        ) : isOfficial ? (
          <div className="space-y-6">
            <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
              <Metric label="Registered" value={dashboard?.total} icon={FileText}/>
              <Metric label="Under review" value={dashboard?.under_review} icon={Clock3}/>
              <Metric label="In progress" value={dashboard?.in_progress} icon={Clock3}/>
              <Metric label="Completed" value={dashboard?.completed} icon={CheckCircle2}/>
            </div>
            <div className="space-y-3">
              <h2 className="font-semibold text-text-primary">Department complaint inbox</h2>
              {inbox.length === 0 ? <div className={cardClass}><p className="text-sm text-text-secondary">No complaints have been assigned to your department yet.</p></div> : inbox.map((item) => (
                <article key={item.id} className={cardClass}>
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-xs text-text-muted">{item.department_name} · {item.status.replaceAll("_", " ")}</p>
                      <h3 className="font-medium text-text-primary mt-1">{item.post_caption}</h3>
                      <p className="text-xs text-text-muted mt-1">Complaint ID: {item.post}</p>
                    </div>
                    <select aria-label="Update complaint status" value={item.status} onChange={(e) => updateStatus(item, e.target.value)} className={inputClass + " sm:max-w-48"}>
                      {["registered", "under_review", "in_progress", "completed", "ignored", "rejected"].map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}
                    </select>
                  </div>
                </article>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-2xl">
            <div className={cardClass + " mb-4"}>
              <div className="flex items-center gap-2 text-text-primary"><ShieldCheck size={20} className="text-primary"/><h2 className="font-semibold">Request Government Verification</h2></div>
              <p className="text-sm text-text-secondary mt-2">Submitting this form does not grant official privileges. Your application must be reviewed and approved by a ResolveNet Super Admin.</p>
            </div>
            <form onSubmit={submitApplication} className={cardClass + " space-y-4"}>
              <label className="block space-y-1"><span className="text-sm text-text-secondary">Department</span><select required className={inputClass} value={form.department} onChange={(e) => setForm({...form, department:e.target.value})}><option value="">Select department</option>{departments.map((d) => <option key={d.id} value={d.id}>{d.name} · {d.city}, {d.state}</option>)}</select></label>
              <label className="block space-y-1"><span className="text-sm text-text-secondary">Official government email</span><input required type="email" className={inputClass} value={form.official_email} onChange={(e) => setForm({...form, official_email:e.target.value})} placeholder="name@department.gov.in"/></label>
              <label className="block space-y-1"><span className="text-sm text-text-secondary">Designation</span><input required maxLength={150} className={inputClass} value={form.designation} onChange={(e) => setForm({...form, designation:e.target.value})} placeholder="e.g. Municipal Officer"/></label>
              <label className="block space-y-1"><span className="text-sm text-text-secondary">Jurisdiction</span><input className={inputClass} value={form.jurisdiction} onChange={(e) => setForm({...form, jurisdiction:e.target.value})} placeholder="City / District / State"/></label>
              <label className="block space-y-1"><span className="text-sm text-text-secondary">Additional verification details</span><textarea rows={3} className={inputClass} value={form.reason} onChange={(e) => setForm({...form, reason:e.target.value})} placeholder="Describe your role and official responsibilities"/></label>
              <button type="submit" className="rounded-full bg-primary text-white px-5 py-2.5 text-sm font-medium hover:opacity-90">Submit verification request</button>
            </form>
          </div>
        )}
      </div>
    </section>
  );
}
