---
name: naming
description: Naming conventions for variables, booleans, functions, parameters, classes, types, components, hooks, constants, and files. Use on /naming for the voice-agent repository.
---

# Naming Conventions

These rules apply to this `voice_agent` repository only, not `onboarding-next`.

- Match the existing file and module style first.
- Never silently rename external contracts such as API fields, database keys, environment variables, routes, or CLI flags.
- Keep edits within the requested scope.
- Prefer intention over implementation details.
- Use one verb per concept: choose consistently between `get`/`fetch`, `create`/`add`, and `delete`/`remove`.
- Avoid filler or cryptic names such as `data`, `info`, `item`, `temp`, `obj`, `val`, `proc`, and `manager`.
- Abbreviations are acceptable only when conventional, such as `id`, `url`, `api`, `db`, `ui`, `http`, `req`, `res`, `err`, and `ctx`.
- Prefer self-descriptive names over terse or robotic names. A reader should understand what a function or guard does without opening it.
- Avoid vague names such as `run`, `exec`, `withAuth`, `withUser`, and `operation`.
- Avoid clumsy compounds such as `executeAsRequiredUser` and `executeAsFeatureUser`.
- Avoid transport or shape suffixes on service functions, including `FromBody`, `FromRequest`, `ByUrl`, `WithRateLimit`, `ForSessionEmail`, and `Authorized`. Name the domain action instead, such as `listNotifications`, `markNotificationsRead`, `verifyEmail`, `resetOnboarding`, or `updateUserStatus`.
- For controller guards and wrapper helpers, use plain `handle*` or `require*` names, with `handler` for the callback parameter: `handleRequest`, `requireSessionUser`, `requireSessionUserId`, `requireSessionEmail`, `requireAuthenticatedUser`, `requireFeatureAccess`, `requireCronRequest`, and `requireAdminRequest`.
- Add units or format when a value is ambiguous: `Ms`, `Sec`, `Min`, `Bytes`, `Cents`, `Pct`, `At`, and `Date`.
- Use singular names for one value and plural names for lists or sets. Use `<value>By<Key>` for maps indexed by a key.

## Language conventions

| Kind | TypeScript / JavaScript / React / Deno | Python | Rule |
|---|---|---|---|
| Variables and parameters | `camelCase` | `snake_case` | Use nouns; more than three arguments or bare booleans should become an options object or keyword arguments. |
| Booleans | `camelCase` | `snake_case` | Prefer `is`, `has`, `can`, `should`, or `was`; avoid negative names. |
| Constants and environment keys | `UPPER_SNAKE_CASE` | `UPPER_SNAKE_CASE` | Use for module constants and environment keys. |
| Functions | `camelCase` | `snake_case` | Use verb plus noun. |
| Handlers | `handleX` / `onX` | `handle_x` / `on_x` | Use `onX` for a prop or callback parameter and `handleX` for its implementation. |
| Classes and types | `PascalCase` | `PascalCase` | Use singular nouns; do not add an `I` prefix to TypeScript interfaces. |
| React components and hooks | `PascalCase` / `useX` | — | Components are nouns; hooks use the `use` prefix. |
| Controllers | `PascalCase` class; self-explanatory file | `PascalCase` class; `snake_case.py` | Name the domain or resource, never `controller.ts` or `handler.ts`. Keep methods and called functions self-explanatory. |
| Services | `PascalCase` `*Service` class; `camelCase` `*Service` singleton | `PascalCase` `*Service` class; `snake_case_service.py` | Prefer focused, class-based SOLID methods. Server services belong in `app/services/`; browser-only services belong in `app/services/client/`. |
| Files | Match the repository: `kebab-case` or `PascalCase` | `snake_case.py` | Match the primary export. |

## Renaming existing symbols

Before renaming, grep all callers and inspect tests. Do not rename public contracts, database keys, environment keys,
routes, or other externally consumed names without an explicit migration plan. Run the repository's typecheck, lint,
tests, or an appropriate diff-based verification after the rename.

The `onboarding-next` architecture check is not part of this skill's workflow. This skill targets `voice_agent`.
