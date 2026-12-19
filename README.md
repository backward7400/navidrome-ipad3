# Navidrome · iPad 3 (iOS 8.4.1)

Cliente web **ultraligero y autónomo** para escuchar música de un servidor **Navidrome** en un iPad 3 (A1430 / iPad3,3) con iOS 8.4.1.

La interfaz web actual de Navidrome no funciona en iOS 8: usa JavaScript moderno y APIs que Safari 8 no tiene. Esta app evita todo eso:

- **ES5 puro** (sin `let`, `const`, flechas, promesas, `fetch` ni módulos).
- **Una sola página** `index.html`; sin build, npm ni dependencias.
- Usa la **API Subsonic** de Navidrome (probada con Navidrome 0.65.0, API 1.16.1).
- Autenticación con **token MD5 + sal**; la contraseña no se guarda, solo el token derivado en `localStorage`.
- **Proxy HTTP local opcional** (`proxy_server.py`) para servir la app y reenviar a Navidrome sin problemas de TLS en iOS 8. Cuando se sirve a través del proxy, la app se configura sola como cliente de ese mismo origen.

## Funciones

- Login contra Navidrome (servidor, usuario y contraseña).
- Inicio: añadidos recientemente, escuchados a menudo y reproducidos recientemente.
- Álbumes con portada, detalle y listado paginado.
- Artistas y sus álbumes.
- Listas de reproducción.
- Búsqueda de artistas, álbumes y canciones.
- Reproductor persistente: cola, play/pausa, anterior/siguiente, aleatorio, repetir (off/cola/pista), barra de progreso con arrastre, portada y título.
- Scrobble a Navidrome (now playing y reproducción completada).
- Ajustes de servidor y calidad: MP3 320/192/128 kbps (transcodificación) u original.

## Arranque rápido con proxy local

Requisitos: Python 3 (solo biblioteca estándar) y acceso de red al servidor Navidrome.

```bash
python3 proxy_server.py --host 0.0.0.0 --port 8081 --upstream http://127.0.0.1:4533
```

Si Navidrome está en otra máquina de la red:

```bash
python3 proxy_server.py --host 0.0.0.0 --port 8081 --upstream http://IP-DEL-SERVIDOR:4533
```

Abrir en el iPad:

```text
http://IP-DEL-PROXY:8081/
```

El proxy inyecta `window.__NAVIDROME_PROXY__="/navidrome"` en el HTML servido y la app usa `http://IP-DEL-PROXY:8081/navidrome` como servidor automáticamente (también funciona `?proxy=1`). La sesión se conserva en `localStorage` de ese origen.

### Docker / Compose

```bash
docker compose up -d
```

Con `docker-compose.yml` como el incluido (red del host, puerto `8081`, upstream `http://127.0.0.1:4533`). Para otro upstream:

```bash
docker run -d --name navidrome-ipad3 --restart unless-stopped --network host \
  -v "$PWD":/app:ro -w /app python:3-alpine \
  python3 /app/proxy_server.py --host 0.0.0.0 --port 8081 --upstream http://IP-DEL-SERVIDOR:4533
```

### Opciones de `proxy_server.py`

- `--host` (por defecto `0.0.0.0`)
- `--port` (por defecto `8081`)
- `--upstream` (por defecto `http://127.0.0.1:4533`)
- `--prefix` (por defecto `/navidrome`)
- `--timeout` (por defecto `180` segundos)
- `--index` (por defecto `index.html` junto al script)

Variables equivalentes: `PROXY_HOST`, `PROXY_PORT`, `NAVIDROME_UPSTREAM`, `NAVIDROME_PREFIX`, `UPSTREAM_TIMEOUT`.

El proxy sirve **solo** `/` e `/index.html`; el resto de archivos del proyecto devuelven `404`. Reenvía `/navidrome/...` al upstream (HTTP o HTTPS), admite rangos HTTP (`206`, `Content-Range`), envía `Cache-Control: no-store` solo en las respuestas estáticas y oculta en logs `ApiKey`, `token`, `password`, `p`, `t` y `s`.

## Uso sin proxy

La página puede servirse por HTTP en otro equipo y apuntar directamente a tu servidor Navidrome (por ejemplo `https://navidrome.example.com`, siempre que exponga CORS). En el iPad 3 la reproducción directa por HTTPS puede fallar por el problema TLS de AVFoundation en iOS 8; en ese caso usar el proxy HTTP local.

El campo de servidor de ejemplo es `https://navidrome.example.com`: escribe tu dominio real en el login o en Ajustes.

## Notas sobre audio en iOS 8.4.1

- Por defecto se pide `format=mp3&maxBitRate=...` para que Navidrome transcodifique a un formato que el iPad 3 reproduce con seguridad (MP3/AAC). Requiere transcodificación activa en Navidrome y `ffmpeg` disponible.
- La opción **Original** solicita `format=raw`: válida para MP3/AAC/ALAC; FLAC puede no reproducirse en iOS 8.
- El elemento `<audio>` es nativo de HTML5 y se controla con una barra propia.

## Seguridad

- El tramo iPad–proxy va por HTTP: usar solo en red local de confianza y no publicar el puerto del proxy en Internet.
- No se guarda la contraseña en el navegador; sí el token derivado (`t`) y la sal (`s`) en `localStorage`.
- El proxy solo escucha en el puerto configurado y solo reenvía al upstream indicado.
- No hay autenticación propia en el proxy: la autenticación la hace Navidrome en cada petición de la API.

## Registro de cambios

Ver [`CHANGELOG.md`](CHANGELOG.md).

## Licencia

GPL-3.0-or-later. Copyright (c) 2026 backward7400. Ver [`LICENSE`](LICENSE).
