# Navidrome · iPad 3 (iOS 8.4.1)

Cliente web **ultraligero y autónomo** para escuchar música de un servidor **Navidrome** en un iPad 3 (A1430 / iPad3,3) con iOS 8.4.1.

- **ES5 puro** (sin `let`, `const`, flechas, promesas, `fetch` ni módulos).
- **Una sola página** `index.html`; sin build, npm ni dependencias.
- Usa la **API Subsonic** de Navidrome (compatible con Navidrome 0.65.0).
- Autenticación con **token MD5 + sal**; la contraseña no se guarda, solo el token derivado en `localStorage`.
- **Proxy HTTP local opcional** (`proxy_server.py`) para servir la app y reenviar a Navidrome por red local sin problemas de TLS en iOS 8.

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

Requisitos: Python 3 y acceso de red al Navidrome (por defecto `http://127.0.0.1:4533` si el proxy corre en el propio NAS).

```bash
python3 proxy_server.py --host 0.0.0.0 --port 8081 --upstream http://192.168.1.10:4533
```

En un PC de la red, el upstream es la IP del servidor:

```bash
python3 proxy_server.py --host 0.0.0.0 --port 8082 --upstream http://192.168.1.10:4533
```

Abrir en el iPad:

```text
http://IP-DEL-PROXY:8082/?proxy=1
```

`?proxy=1` guarda `http://IP-DEL-PROXY:PUERTO/navidrome` como servidor y conserva la sesión.

Opciones de `proxy_server.py`:

- `--host` (por defecto `0.0.0.0`)
- `--port` (por defecto `8081`)
- `--upstream` (por defecto `http://127.0.0.1:4533`)
- `--prefix` (por defecto `/navidrome`)
- `--timeout` (por defecto `180` segundos)
- `--index` (por defecto `index.html` junto al script)

Variables equivalentes: `PROXY_HOST`, `PROXY_PORT`, `NAVIDROME_UPSTREAM`, `NAVIDROME_PREFIX`, `UPSTREAM_TIMEOUT`.

El proxy sirve **solo** `/` e `/index.html`; el resto de archivos del proyecto devuelven `404`. Reenvía `/navidrome/...` al upstream (HTTP o HTTPS), admite rangos HTTP (`206`, `Content-Range`) y oculta en logs `ApiKey`, `token`, `password`, `p`, `t` y `s`.

## Uso sin proxy

La página puede servirse por HTTP en otro equipo y apuntar directamente a `https://navidrome.example.com` (Navidrome expone CORS `*`). En el iPad 3 la reproducción directa por HTTPS puede fallar por el problema TLS de AVFoundation en iOS 8; en ese caso usar el proxy HTTP local.

## Notas sobre audio en iOS 8.4.1

- Por defecto se pide `format=mp3&maxBitRate=...` para que Navidrome transcodifique a un formato que el iPad 3 reproduce con seguridad (MP3/AAC). Requiere transcodificación activa en Navidrome.
- La opción **Original** solicita `format=raw`: válida para MP3/AAC/ALAC; FLAC puede no reproducirse en iOS 8.
- El elemento `<audio>` es nativo de HTML5 y se controla con una barra propia.

> Para desplegar en el servidor y dejarlo como servicio, consulta [`DESPLIEGUE_NAS.md`](DESPLIEGUE_NAS.md).

## Seguridad

- El tramo iPad–proxy va por HTTP: usar solo en red local de confianza y no publicar el puerto del proxy en Internet.
- No se guarda la contraseña en el navegador; sí el token derivado (`t`) y la sal (`s`) en `localStorage`.
- El proxy solo escucha en el puerto configurado y solo reenvía al upstream indicado.
