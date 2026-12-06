import React from "react";
import { Link } from "react-router-dom";
import { MapPin, ShieldCheck } from "lucide-react";

const timeAgo = (dateString) => {
  const seconds = Math.floor((Date.now() - new Date(dateString)) / 1000);
  const units = [["y", 31536000], ["mo", 2592000], ["d", 86400], ["h", 3600], ["m", 60]];
  for (const [label, secs] of units) {
    const value = Math.floor(seconds / secs);
    if (value >= 1) return `${value}${label} ago`;
  }
  return "just now";
};

const PostAuthorHeader = ({ author, city, state, createdAt }) => (
  <div className="flex items-center gap-3 px-4 py-3">
    <Link to={author?.id ? `/dashboard/users/${author.id}` : "#"} aria-label={`View ${author?.full_name || author?.username || "author"} profile`} className="w-9 h-9 rounded-full bg-card border border-border flex items-center justify-center overflow-hidden shrink-0">
      {author?.avatar_url ? <img src={author.avatar_url} alt="" className="w-full h-full object-cover"/> : <span className="text-sm font-semibold text-text-secondary">{author?.full_name?.[0]?.toUpperCase() || "?"}</span>}
    </Link>
    <div className="min-w-0">
      <div className="flex flex-wrap items-center gap-1.5">
        <Link to={author?.id ? `/dashboard/users/${author.id}` : "#"} className="text-sm font-medium text-text-primary hover:underline underline-offset-4">{author?.full_name || author?.username}</Link>
        {author?.is_government_official && <span className="inline-flex items-center gap-1 rounded-full bg-success/10 px-2 py-0.5 text-[10px] font-semibold text-success"><ShieldCheck size={11}/> Verified government</span>}
      </div>
      {author?.is_government_official && author.departments?.length > 0 && <p className="text-[11px] text-text-secondary">{author.departments.map((department) => department.name + (department.jurisdiction ? " · " + department.jurisdiction : "")).join(" / ")}</p>}
      {(city || state) && <p className="text-xs text-text-secondary flex items-center gap-1"><MapPin className="w-3 h-3"/>{[city, state].filter(Boolean).join(", ")}</p>}
    </div>
    <span className="ml-auto text-xs text-text-muted whitespace-nowrap">{timeAgo(createdAt)}</span>
  </div>
);

export default PostAuthorHeader;
