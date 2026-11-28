import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { base44 } from "@/api/base44Client";

export default function OriginalDocumentLink({ fileUri }) {
  const [link, setLink] = useState(null);
  useEffect(() => {
    if (!fileUri) return;
    let active = true;
    base44.integrations.Core.CreateFileSignedUrl({ file_uri: fileUri, expires_in: 900 })
      .then(({ signed_url }) => {
        if (active) setLink({ fileUri, url: signed_url, error: !signed_url });
      })
      .catch(() => {
        if (active) setLink({ fileUri, error: true });
      });
    return () => { active = false; };
  }, [fileUri]);

  if (!fileUri) return null;
  if (link?.fileUri !== fileUri) {
    return <span role="status" className="text-[11.5px] text-muted-foreground">Preparing original file link…</span>;
  }
  if (link.error) {
    return <span role="status" className="text-[11.5px] text-muted-foreground">The original file link is unavailable.</span>;
  }
  return (
    <a href={link.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 text-[11.5px] font-medium text-primary hover:underline">
      <ExternalLink className="h-3 w-3" />
      Open original file
    </a>
  );
}