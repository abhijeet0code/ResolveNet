import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bell, Heart, MessageCircle, Lightbulb, Building2, ShieldCheck,
  CheckCheck, Clock3, ArrowUpRight, LoaderCircle,
} from "lucide-react";
import axiosInstance from "../../config/axiosInstance";

const iconFor = (type) => {
  if (type === "like") return Heart;
  if (type === "comment" || type === "suggestion_reply") return MessageCircle;
  if (type === "suggestion" || type === "suggestion_upvote") return Lightbulb;
  if (type === "verification") return ShieldCheck;
  if (["department_assigned", "government_status", "official_response", "collaboration"].includes(type)) return Building2;
  return Bell;
};

const relativeTime = (value) => {
  const date = new Date(value);
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return "Just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`;
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short" });
};

const NotificationBell = () => {
  const navigate = useNavigate();
  const rootRef = useRef(null);
  const fetchingRef = useRef(false);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async (showLoader = false) => {
    if (!localStorage.getItem("token")) {
      if (showLoader) setLoading(false);
      return;
    }
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    if (showLoader) setLoading(true);
    try {
      const { data } = await axiosInstance.get("/api/notifications/");
      setItems(Array.isArray(data.results) ? data.results : []);
      setUnread(Number(data.unread_count) || 0);
      setError("");
    } catch {
      setError("Notifications couldn't be loaded. Please try again.");
    } finally {
      fetchingRef.current = false;
      if (showLoader) setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh(true);
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") refresh(false);
    }, 5000);
    const refreshOnFocus = () => refresh(false);
    document.addEventListener("visibilitychange", refreshOnFocus);
    window.addEventListener("focus", refreshOnFocus);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refreshOnFocus);
      window.removeEventListener("focus", refreshOnFocus);
    };
  }, [refresh]);

  useEffect(() => {
    const closeOnOutside = (event) => {
      if (rootRef.current && !rootRef.current.contains(event.target)) setOpen(false);
    };
    const closeOnEscape = (event) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", closeOnOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", closeOnOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, []);

  const markRead = async (item) => {
    if (!item.is_read) {
      setItems((current) => current.map((entry) => entry.id === item.id ? { ...entry, is_read: true } : entry));
      setUnread((count) => Math.max(0, count - 1));
      try {
        await axiosInstance.patch(`/api/notifications/${item.id}/read/`);
      } catch {
        refresh(false);
      }
    }
    if (item.target_url) navigate(item.target_url);
    setOpen(false);
  };

  const markAllRead = async () => {
    const previous = items;
    setItems((current) => current.map((item) => ({ ...item, is_read: true })));
    setUnread(0);
    try {
      await axiosInstance.post("/api/notifications/read-all/");
    } catch {
      setItems(previous);
      refresh(false);
    }
  };

  return (
    <div className="relative" ref={rootRef}>
      <button
        type="button"
        onClick={() => { setOpen((value) => !value); if (!open) refresh(false); }}
        aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
        aria-expanded={open}
        className="relative flex h-10 w-10 items-center justify-center rounded-full text-text-secondary transition hover:bg-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
      >
        <Bell className="h-5 w-5" strokeWidth={1.7} />
        {unread > 0 && (
          <span className="absolute right-1 top-1 flex h-[17px] min-w-[17px] items-center justify-center rounded-full bg-[#B84A3A] px-1 text-[10px] font-semibold leading-none text-white">
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>

      {open && (
        <section
          role="dialog"
          aria-label="Notifications"
          className="absolute right-0 top-[calc(100%+12px)] z-[80] flex max-h-[calc(100vh-100px)] w-[min(410px,calc(100vw-24px))] flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-[0_18px_60px_rgba(25,35,27,0.18)]"
        >
          <header className="flex items-center justify-between border-b border-border px-5 py-4">
            <div>
              <h2 className="text-base font-semibold text-text-primary">Notifications</h2>
              <p className="mt-0.5 text-xs text-text-secondary">Your activity from the last 30 days</p>
            </div>
            <button
              type="button"
              onClick={markAllRead}
              disabled={unread === 0}
              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-xs font-medium text-primary transition hover:bg-secondary disabled:cursor-not-allowed disabled:opacity-40"
            >
              <CheckCheck className="h-4 w-4" /> Mark all read
            </button>
          </header>

          <div className="min-h-0 flex-1 overflow-y-auto">
            {loading && items.length === 0 ? (
              <div className="flex items-center justify-center gap-2 px-5 py-12 text-sm text-text-secondary">
                <LoaderCircle className="h-4 w-4 animate-spin" /> Loading notifications
              </div>
            ) : error && items.length === 0 ? (
              <div className="px-5 py-10 text-center">
                <p className="text-sm text-text-secondary">{error}</p>
                <button onClick={() => refresh(true)} className="mt-3 text-sm font-medium text-primary">Try again</button>
              </div>
            ) : items.length === 0 ? (
              <div className="flex flex-col items-center px-6 py-12 text-center">
                <span className="flex h-14 w-14 items-center justify-center rounded-full bg-secondary text-text-secondary">
                  <Bell className="h-6 w-6" strokeWidth={1.5} />
                </span>
                <p className="mt-4 text-sm font-semibold text-text-primary">You're all caught up</p>
                <p className="mt-1 max-w-[240px] text-xs leading-5 text-text-secondary">Likes, comments and important complaint updates will appear here.</p>
              </div>
            ) : (
              <div className="divide-y divide-border/70">
                {items.map((item) => {
                  const Icon = iconFor(item.event_type);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => markRead(item)}
                      className={`group flex w-full items-start gap-3 px-4 py-4 text-left transition hover:bg-secondary/70 ${item.is_read ? "bg-surface" : "bg-[#F4F7F1]"}`}
                    >
                      <span className="relative mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-secondary text-primary">
                        {item.actor_avatar ? (
                          <img src={item.actor_avatar} alt="" className="h-full w-full object-cover" />
                        ) : (
                          <Icon className="h-[18px] w-[18px]" strokeWidth={1.8} />
                        )}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-[13px] leading-[1.55] text-text-primary">
                          {item.actor_name && item.event_type !== "like" ? <strong className="font-semibold">{item.actor_name} </strong> : null}
                          {item.message}
                        </span>
                        <span className="mt-1.5 flex items-center gap-1 text-[11px] text-text-secondary">
                          <Clock3 className="h-3 w-3" /> {relativeTime(item.created_at)}
                        </span>
                      </span>
                      {!item.is_read && <span className="mt-3 h-2 w-2 shrink-0 rounded-full bg-primary" />}
                      <ArrowUpRight className="mt-2 h-4 w-4 shrink-0 text-text-secondary opacity-0 transition group-hover:opacity-100" />
                    </button>
                  );
                })}
              </div>
            )}
          </div>
          <footer className="border-t border-border px-5 py-3 text-center text-[11px] text-text-secondary">
            Only you can see your notifications
          </footer>
        </section>
      )}
    </div>
  );
};

export default NotificationBell;
