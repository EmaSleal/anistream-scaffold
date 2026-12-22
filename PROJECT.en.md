---
titulo: "Anistream"

descripcion_corta: "Anime streaming platform with a unified catalog, same-day simulcasts, sub and dub, watch progress and personal lists, with no ads and no subscription."
---

## Description

Anistream is an anime streaming web platform that brings classic series and current-season simulcasts together in a single catalog. Users sign in with Google and get a personalized experience: a featured-series carousel, a "Continue Watching" row showing the time left on each episode, recommendations, watchlists and progress synced across devices.

The catalog can be browsed by genre, year and season, and the simulcasts section lists the episodes that recently aired in Japan, flagging the ones already watched. Each series shows its seasons and parts (cours) as tabs, with subbed or dubbed audio when available. The web player uses HLS for adaptive playback on desktop and mobile.

## Challenge

Content comes from several sources with different structures, titles and episode numbering, all of which change without notice. That information had to be merged into one consistent catalog, enriched with reliable metadata (synopses, genres, seasons, cover art) and kept current for simulcasts within hours of broadcast, without duplicating episodes or mixing up seasons or parts of the same series.

On top of that came infrastructure constraints: serving video reliably from self-hosted storage, organizing downloads so a media server can read them, and keeping operating costs to a minimum.

## Solution

The system is split into three services:

- **Frontend (Next.js 15 + React 19 + TypeScript):** App Router with per-route rendering (SSG/ISR for the catalog and series pages, client-side for lists and progress), zero-runtime CSS Modules, NextAuth (Google) authentication and an hls.js-based player.
- **API and scraper (Python + Flask):** normalizes content from the different sources, enriches it with external metadata and stores it in Supabase/PostgreSQL. A scheduler (APScheduler) checks simulcasts periodically, recovers missing episodes and detects numbering offsets before applying changes.
- **Disk API (FastAPI):** manages downloads to the NAS and organizes them in a franchise-grouped layout that Jellyfin can read.

Everything is deployed with Docker, and development relies on automated tests (pytest and the frontend suite) plus strict type checking.

## Result

The platform is in production with a catalog of more than 248 series, simulcasts available the same day they air in Japan, and seamless viewing across devices, with no ads and no subscription. The modular architecture makes it possible to add new content sources or features without affecting the rest of the system.
