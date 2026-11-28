# Portal core spec (draft 1, 2026-11-28)

The new portal is a small **core** that loads **features**. Each feature is self-contained. It can be turned on or
off, updated, or fail without affecting any other feature. Admin and permission settings for every feature live in
one place, the **Admin** feature.

Code in this repo follows `CODING_RULES.md`. This spec adds the rules for the core and for features.

**The one rule of the core (C-0):** the core grows only when **two or more features** need the same thing. A need
that one feature has is handled inside that feature. Adding to the core is a spec change and needs Joel's yes.

---

## 1. What stays the same

The rewrite changes structure, not technology. Same stack as the live portal: Python FastAPI, SQLAlchemy and SQLite
(WAL) on `tph-portal-vm`, Caddy in front, NSSM service, React 18 + Vite PWA. Same styles: `PORTAL_DESIGN_STANDARDS.md`
and the live portal.

## 2. Layout

```
core/                     the core (section 3), and nothing else
  systems/                the one Simpro and one Acumatica transport (C-5)
features/<key>/           one folder per feature (section 4)
  manifest.py             what the core needs to know (section 5)
  routes.py  models.py  migrations/  ui/  tests/
  PROOF.md                the feature's proof table (section 9)
shell/                    the web app frame: sign-in, home tiles, navigation, shared UI parts
```

## 3. Core services

The complete list. Anything not listed is not in the core.

| # | Service | What it does |
|---|---|---|
| C-1 | **Identity** | Signs the person in (Microsoft) and hands every route the signed-in person. Features never look up identity themselves. |
| C-2 | **`can(person, key)`** | The one permission check (section 6). The same check decides whether a tile is shown and whether a route answers. |
| C-3 | **Loader** | Reads each feature's manifest, runs its migrations, mounts its routes under `/api/<key>/` behind `can()`, starts its jobs. |
| C-4 | **Isolation** | A feature that fails to load or migrate answers 503 and its tile disappears. A feature that hangs is held to its own request cap. Every other feature runs normally. |
| C-5 | **Systems** | The one transport for Simpro and the one for Acumatica: timesheet v3's `wire`, `send` and `Pacer`. Every write is send → read back → match. The pacer holds the shared Simpro budget (at most 5 req/s, 2 in flight) for the whole portal. |
| C-6 | **Audit** | The one audit writer: who, what, when, outcome. |
| C-7 | **Database** | One database. Each feature's tables change only through that feature's migrations. |
| C-8 | **Notify** | The one way to send a Teams or email message. |
| C-9 | **Settings and secrets** | Reads config and secrets for features. Secrets are never logged, and they are masked in every log line. |

**Admin is a feature, not core.** It uses C-2's stored settings to switch features on or off and edit access. It
knows only what each manifest declares, never a feature's internals.

## 4. Feature rules

- **F-1 Depend only on the core.** A feature imports `core` and its own folder. Never another feature, never old
  portal code.
- **F-2 Every table has one owner.** Only the owning feature writes it. A feature that needs another feature's data
  calls a read function the owner lists in `provides` (section 5), through the core. If the owner is off, the call
  returns "not available" and the caller shows that in plain words.
- **F-3 No feature requires another to be on.** If one does, the shared part belongs in the core (C-0) or the two are
  one feature.
- **F-4 Endpoint calls live in the feature, until shared.** A feature writes its own Simpro and Acumatica calls on
  top of C-5. When a second feature needs the same call, it moves to `core/systems/` (C-0). Each outside resource
  (for example, Simpro work orders) has one writer in the whole portal.
- **F-5 Off means off.** A feature switched off shows no tile, its routes answer "not enabled", and its jobs don't
  run. Its data stays untouched.

## 5. The manifest

Ten fields. A feature that needs something the manifest has no field for handles it inside itself. There is no
`extra` field.

| Field | Meaning |
|---|---|
| `key` | Short name; also the route prefix `/api/<key>/` |
| `label`, `icon` | The home tile |
| `access` | The feature's permission key and its sub-keys (section 6) |
| `router` | Its routes. The core mounts them; the feature never does |
| `ui` | Its screen entry point under `ui/` |
| `tables` | The tables it owns (F-2) |
| `migrations` | Its schema steps, in order |
| `settings` | What Admin can change for it, with defaults |
| `jobs` | Scheduled work, if any (for example, a 60-minute sync) |
| `provides` | Read functions other features may call (F-2) |

No core version field: the core and its features ship together from one repo, so the test suite catches a break.

## 6. Permissions

- **P-1 One check.** `can(person, key)` answers every access question: tile, route and action.
- **P-2 Acumatica roles decide** (PROJECT-COS-STANDARDS §4). Each permission key maps to Acumatica roles or rights.
  Admin edits that mapping. No per-person grants.
- **P-3 Sub-keys need their parent.** Someone who can't open a feature never reaches its parts.
- **P-4 Admin always reachable.** A short config list of admin employee IDs reaches the Admin feature even when
  Acumatica can't be asked, so an outage never locks out the people who would fix it. Admin only.
- **P-5 No portal gates.** `can()` answers "may this person use this?" and nothing more. Business rules (approval,
  locks, holds) are Acumatica's or Simpro's, and their answer is shown in plain words.

## 7. Web app

The shell owns sign-in, the home page (the tiles from `can()`), navigation and the shared UI parts. Each feature's
screens live in its own `ui/` folder and import only the shell's shared parts, never another feature's screens.

## 8. Moving from the old portal

- **M-1 Feature by feature, onto staging first.** Order: timesheet (on v3), then PO (rebuilt spec-first), then the
  small modules that already follow the old contract (companyapps, dashboards, help, offerletters, orgchart,
  sandboxvm, trail).
- **M-2 The old portal gets bug fixes only.** New features are built here. Each old-portal fix adds a line to
  `PARITY.md`: what broke, and the rule the new portal must keep.
- **M-3 Data plan before cutover.** For each old table: moves, is rebuilt, or is left behind. Rehearse the move on
  staging at least twice.
- **M-4 Staging uses test systems only:** the Total VM for Acumatica, test jobs in Simpro.
- **M-5 Cutover when every proof table is green** and the move has been rehearsed. Then the old portal is retired.

## 9. Done means proven

Each feature keeps `PROOF.md`: one row per behaviour, with pass/run, evidence and timing, as in timesheet v3. The core
keeps its own, with rows for C-1 to C-9, isolation (a broken feature doesn't affect the others), and on/off for every
feature. "Ready to move" is a fact: every row green.

## 10. Out of scope for the core

Feature-specific helpers (org chart, Sandbox VM power, dashboard links, help catalogues, tile status). Plugin
versioning. Per-feature exceptions to isolation. Each of these lives in its feature, or isn't built.

## 11. Open decisions (for Joel, through AOcos)

1. **Outside accounts.** On 10-17 Joel asked for non-employee users granted through Admin. P-2 says Acumatica roles
   decide, with no per-person grants. Either outside accounts are a stated exception to P-2, or they get Acumatica
   roles.
2. **Kiosk.** The BMEK kiosk runs as a second service on port 8001. Is it a feature in this core, or a separate app
   that uses `core/systems`?
3. **Repo.** A new repo (claim it before building, per the org rules) or a branch of `tph-portal`?
4. **SQLite.** It stays for now. Revisit only if a feature measures a real limit.
