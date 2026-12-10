"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

const LINKS = [
  { href: "/studio", label: "Studio" },
  { href: "/network", label: "Network" },
  { href: "/log", label: "Log" },
  { href: "/compare", label: "Compare" },
  { href: "/study", label: "Study" },
  { href: "/atlas", label: "Atlas" },
  { href: "/library", label: "Library" },
];

export default function TopBar() {
  const path = usePathname();
  const [server, setServer] = useState<"checking" | "online" | "offline">("checking");
  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((b) => setServer(b && b.ok === true && b.service === "archosaur" ? "online" : "offline"))
      .catch(() => setServer("offline"));
  }, []);
  return (
    <header className="topbar">
      <Link href="/" className="brand" aria-label="ARCHOSAUR home">
        <b>ARCHOSAUR</b>
        <span>From genes to form</span>
      </Link>
      <nav className="topnav" aria-label="Lab sections">
        {LINKS.map((l) => (
          <Link key={l.href} href={l.href} aria-current={path?.startsWith(l.href) ? "page" : undefined}>
            {l.label}
          </Link>
        ))}
      </nav>
      <span className="status" role="status">
        Solver server:{" "}
        <span style={{ color: server === "online" ? "var(--teal)" : server === "offline" ? "var(--danger)" : undefined }}>
          {server}
        </span>
      </span>
    </header>
  );
}
