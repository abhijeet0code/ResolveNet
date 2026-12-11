import React from "react";
import { Heart, Image as ImageIcon, MessageCircle } from "lucide-react";
import { Link } from "react-router-dom";

function getTileData(item, mode) {
  const post = mode === "collaborations" ? item.post : item;
  if (!post?.id) return null;
  const media = post.media?.find((entry) => entry.image_url);
  const title = mode === "collaborations"
    ? (item.suggestion?.title || item.suggestion?.description || item.title || post.caption)
    : post.caption;
  const department = mode === "collaborations"
    ? [item.department_name, item.department_jurisdiction].filter(Boolean).join(" · ")
    : (post.government_departments || []).map((entry) => entry.name).filter(Boolean).join(" · ");
  return {
    id: mode === "collaborations" ? item.id : post.id,
    postId: post.id,
    image: media?.image_url || null,
    alt: media?.alt_text || title || "Complaint image",
    title: title || "Untitled complaint",
    department,
    likes: post.likes_count ?? 0,
    comments: post.comments_count ?? 0,
  };
}

export default function GovernmentPostGrid({ items = [], mode = "tagged" }) {
  const tiles = items.map((item) => getTileData(item, mode)).filter(Boolean);

  if (!tiles.length) {
    return (
      <p className="py-12 text-center text-sm text-text-muted">
        {mode === "collaborations" ? "No government collaborations yet." : "No complaints have been tagged to this department yet."}
      </p>
    );
  }

  return (
    <div className="grid grid-cols-3 gap-1 sm:gap-2" aria-label={mode === "collaborations" ? "Government collaboration posts" : "Department-tagged complaints"}>
      {tiles.map((tile) => (
        <Link
          key={tile.id}
          to={`/dashboard/posts/${tile.postId}`}
          aria-label={`${mode === "collaborations" ? "Collaborated on" : "Tagged complaint"}: ${tile.title}. ${tile.likes} likes and ${tile.comments} comments.`}
          className="group relative block aspect-square min-w-0 overflow-hidden bg-card focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        >
          {tile.image ? (
            <img src={tile.image} alt={tile.alt} loading="lazy" className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-[1.02] group-focus-visible:scale-[1.02]" />
          ) : (
            <div className="flex h-full w-full flex-col items-center justify-center gap-2 bg-secondary px-2 text-center text-text-muted">
              <ImageIcon className="h-6 w-6" strokeWidth={1.5}/>
              <span className="line-clamp-3 text-xs">{tile.title}</span>
            </div>
          )}
          <div className="pointer-events-none absolute inset-0 flex flex-col justify-center bg-black/0 px-2 text-white opacity-0 transition-colors duration-150 group-hover:bg-black/55 group-hover:opacity-100 group-focus-visible:bg-black/55 group-focus-visible:opacity-100">
            <div className="flex items-center justify-center gap-4 text-sm font-semibold">
              <span className="inline-flex items-center gap-1.5"><Heart className="h-4 w-4 fill-white" />{tile.likes}</span>
              <span className="inline-flex items-center gap-1.5"><MessageCircle className="h-4 w-4 fill-white" />{tile.comments}</span>
            </div>
            <span className="mt-3 line-clamp-2 text-center text-xs leading-4">{tile.title}</span>
          </div>
          {mode === "collaborations" && (
            <span className="absolute bottom-1.5 left-1.5 max-w-[calc(100%-12px)] truncate bg-background/90 px-2 py-1 text-[10px] font-medium text-text-primary">
              Government collaborated
            </span>
          )}
          {tile.department && mode === "tagged" && (
            <span className="absolute bottom-1.5 left-1.5 max-w-[calc(100%-12px)] truncate bg-background/90 px-2 py-1 text-[10px] font-medium text-text-primary">
              {tile.department}
            </span>
          )}
        </Link>
      ))}
    </div>
  );
}
