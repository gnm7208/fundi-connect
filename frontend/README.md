# Fundi Connect website

React 19, TypeScript, Vite and TanStack Query, with hand-written CSS. The [main README](../README.md) covers the whole
project, the server and the settings.

## Run it

Start the server on port 5050 first (see the main README), then:

```sh
npm install
npm run dev
```

Calls to `/api` go to `http://localhost:5050`. Set `VITE_API_PROXY_TARGET` for another address.

## Checks

```sh
npm run lint
npm test
npm run build
```

## Layout

- `src/features/`: one folder for each part of the app, such as jobs, bookings, wallet and admin
- `src/components/`: shared parts, with the basic ones in `ui/`
- `src/lib/`: server calls (`api.ts`), money and dates (`format.ts`), photo uploads, installing
- `src/context/`, `src/hooks/`: who is signed in, and short messages
- `src/styles/`: `tokens.css` holds the colours and sizes that the other files use
- `src/test/`: test setup, and tests of staying signed in

Everything named `VITE_` is readable in the published page, so secrets belong on the server.
