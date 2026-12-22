---
publicar: true

titulo: "Anistream"

descripcion_corta: "Plataforma de streaming de anime con catálogo unificado, simulcasts del día, sub y dub, progreso de visualización y listas personales, sin anuncios ni suscripción."

categoria: "FullStack"

estado: "En desarrollo"

tecnologias:
  - "Next.js"
  - "React"
  - "TypeScript"
  - "CSS Modules"
  - "hls.js"
  - "NextAuth"
  - "Python"
  - "Flask"
  - "FastAPI"
  - "Supabase"
  - "PostgreSQL"
  - "APScheduler"
  - "Docker"

fecha_inicio: "2026-06-03"

url_demo: "https://anistream.astro-solutions.net"

imagenes:
  - src: "docs/images/project/01-home.webp"
    alt: "Inicio de Anistream con serie destacada, Continuar viendo y recomendaciones personalizadas"
  - src: "docs/images/project/02-browse-generos.webp"
    alt: "Explorador del catálogo con filtros por género, año y temporada"
  - src: "docs/images/project/03-simulcasts.webp"
    alt: "Sección de simulcasts con los episodios emitidos recientemente y las series en emisión"
  - src: "docs/images/project/04-landing.webp"
    alt: "Página de bienvenida con carrusel destacado y resumen de funcionalidades"
  - src: "docs/images/project/05-landing-faq.webp"
    alt: "Página de bienvenida con series populares, preguntas frecuentes e inicio de sesión con Google"
---

## Descripción

Anistream es una plataforma web de streaming de anime que reúne en un solo catálogo series clásicas y simulcasts de la temporada en curso. Los usuarios inician sesión con Google y obtienen una experiencia personalizada: carrusel de series destacadas, sección "Continuar viendo" con el tiempo restante de cada episodio, recomendaciones, listas de seguimiento y progreso sincronizado entre dispositivos.

El catálogo se puede explorar por género, año y temporada, y la sección de simulcasts muestra los episodios emitidos recientemente en Japón, marcando los ya vistos. Cada serie presenta sus temporadas y partes (cours) en pestañas, con audio subtitulado o doblado cuando está disponible. El reproductor web usa HLS para reproducir de forma adaptativa en escritorio y móvil.

## Desafío

El contenido proviene de varias fuentes con estructuras, nombres y numeraciones de episodios distintas, que además cambian sin aviso. Había que unificar esa información en un catálogo coherente, enriquecerla con metadatos confiables (sinopsis, géneros, temporadas, portadas) y mantener los simulcasts al día pocas horas después de su emisión, sin duplicar episodios ni mezclar temporadas o partes de una misma serie.

A esto se sumaban restricciones de infraestructura: servir video de forma estable desde almacenamiento propio, organizar las descargas para que sean compatibles con un servidor multimedia y sostener todo con un costo operativo mínimo.

## Solución

El sistema se divide en tres servicios:

- **Frontend (Next.js 15 + React 19 + TypeScript):** App Router con renderizado por ruta (SSG/ISR para catálogo y fichas de series, cliente para listas y progreso), CSS Modules sin dependencias de runtime, autenticación con NextAuth (Google) y reproductor basado en hls.js.
- **API y scraper (Python + Flask):** normaliza el contenido de las distintas fuentes, lo enriquece con metadatos externos y lo guarda en Supabase/PostgreSQL. Un planificador (APScheduler) revisa los simulcasts periódicamente, recupera episodios faltantes y detecta desfases en la numeración antes de aplicar cambios.
- **Disk API (FastAPI):** gestiona las descargas al NAS y las organiza en una estructura agrupada por franquicia, compatible con Jellyfin.

Todo se despliega con Docker, y el desarrollo se apoya en pruebas automatizadas (pytest y la suite del frontend) junto con chequeo estricto de tipos.

## Resultado

La plataforma está en producción con un catálogo de más de 248 series, simulcasts disponibles el mismo día de su emisión en Japón y una experiencia de visualización continua entre dispositivos, sin anuncios ni suscripción. La arquitectura modular permite incorporar nuevas fuentes de contenido o funcionalidades sin afectar al resto del sistema.
