import { NavLink } from "react-router-dom";
import type { ReactNode } from "react";

const links = [
  ["/", "Overview"],
  ["/map", "Map & Explorer"],
  ["/analysis", "Empirical Analysis"],
  ["/policy", "Policy Lab"],
  ["/findings", "Findings"],
  ["/methodology", "Methodology"],
  ["/publications", "Publications"],
  ["/about", "About"],
] as const;

export function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-paper text-ink">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="border-b border-mist bg-navy text-paper">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-5 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-xs uppercase tracking-[0.22em] text-gold">Bunker Hill Community College</p>
            <h1 className="font-serif text-2xl md:text-3xl">Massachusetts Housing Economics Lab</h1>
            <p className="mt-1 max-w-2xl text-sm text-paper/80">
              Observed municipal evidence for all 351 cities and towns, with a separately labeled hypothetical simulator.
            </p>
          </div>
          <p className="text-sm text-paper/80">Wilfred Assolloh</p>
        </div>
        <nav aria-label="Primary" className="border-t border-white/10">
          <ul className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-2 py-2 text-sm">
            {links.map(([to, label]) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={to === "/"}
                  className={({ isActive }) =>
                    `block whitespace-nowrap rounded px-3 py-2 ${
                      isActive ? "bg-paper text-navy" : "text-paper/90 hover:bg-white/10"
                    }`
                  }
                >
                  {label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </header>
      <main id="main" className="mx-auto max-w-7xl px-4 py-8">
        {children}
      </main>
      <footer className="border-t border-mist px-4 py-6 text-sm text-navy/80">
        <div className="mx-auto max-w-7xl">
          Observed statistics come from Census ACS, Census BPS, BLS CPI-U, and Census TIGER files. Policy Lab figures
          are hypothetical. Contact: wilfred.assolloh@bhcc.edu
        </div>
      </footer>
    </div>
  );
}
