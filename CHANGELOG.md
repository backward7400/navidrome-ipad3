# Historial de cambios · Navidrome iPad 3

## 25 de diciembre de 2026 · Pistas transcodificadas y repintado en iOS 8

- `proxy_server.py`: cuando el upstream responde `200` a una petición con `Range`, o entrega el cuerpo sin `Content-Length` (pistas transcodificadas por Navidrome), el proxy lee la respuesta completa (tope 256 MB), la guarda 10 min en memoria (tope 64 MB, LRU) y la sirve como un fichero normal: `Content-Length`, `Accept-Ranges: bytes`, `206` con `Content-Range` y `416` si el rango se sale. Evita que Safari de iOS 8 reinicie en bucle las pistas transcodificadas. Las respuestas `206` y JSON siguen pasando tal cual.
- `index.html`: `setContent()` saca y repone el contenedor de scroll (en la misma tarea, sin parpadeo) para que WebKit con `-webkit-overflow-scrolling: touch` repinte el contenido nuevo sin esperar a que el usuario haga scroll.

## 19 de diciembre de 2026 · Revisión y publicación

- Revisión de código y correcciones:
  - El proxy inyecta `window.__NAVIDROME_PROXY__="/navidrome"` en `<head>` y `boot()` lo lee antes de `?proxy=1`; así la app usa el proxy también al abrir `/` o un icono de pantalla de inicio sin query.
  - `Cache-Control: no-store` limitado a respuestas estáticas; las respuestas proxy conservan las cabeceras de Navidrome.
  - `loadAlbums(false)` comprueba carga/fin antes de incrementar `viewToken` (botón «Cargar más»).
  - Servidor por defecto y placeholder de ejemplo genéricos (`https://navidrome.example.com`).
  - Texto de Ajustes limpiado.
- Añadido `docker-compose.yml` y documentación de uso con Docker.
- Documentación revisada y datos de infraestructura retirados del repositorio público.

## 19 de diciembre de 2026 · Creación inicial

- Creado `index.html`:
  - Cliente ES5 puro de archivo único, tema oscuro y acento naranja.
  - Login con sal + token MD5 (sin guardar contraseña).
  - Inicio (recientes, frecuentes, nuevos), álbumes paginados, artistas, listas, búsqueda y ajustes.
  - Reproductor persistente con cola, play/pausa, anterior/siguiente, aleatorio, repetir, barra de progreso táctil y scrobble.
  - Selector de calidad (MP3 320/192/128 u original).
  - Barra superior con iconos SVG y pestaña activa resaltada; controles del reproductor con iconos SVG.
- Creado `proxy_server.py`:
  - Sirve solo `/` e `/index.html`.
  - Reenvía `/navidrome/...` a un upstream HTTP o HTTPS configurable.
  - Streaming por bloques con `read1`, soporte de rangos y redirecciones `Location` reescritas bajo el prefijo.
  - Logs con parámetros sensibles ocultos.
  - Opciones CLI/variables de entorno y puerto por defecto `8081`.
- Verificado MD5 contra vectores estándar y UTF-8.
- Prueba funcional con mock de Navidrome en Chromium headless y contra Navidrome real (`ping.view`).
- Licencia GPL-3.0.