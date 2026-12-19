# Historial de cambios · Navidrome iPad 3

## 19 de diciembre de 2026 · Creación inicial

- Creada la carpeta del proyecto `/home/user/navidrome-ipad3`.
- Localizado Navidrome en `192.168.1.10:4533`, versión `0.65.0` (API Subsonic 1.16.1), también accesible en `https://navidrome.example.com`. CORS `*`.
- Creado `index.html`:
  - Cliente ES5 puro de archivo único, tema oscuro y acento naranja.
  - Login con sal + token MD5 (sin guardar contraseña).
  - Inicio (recientes, frecuentes, nuevos), álbumes paginados, artistas, listas, búsqueda y ajustes.
  - Reproductor persistente con cola, play/pausa, anterior/siguiente, aleatorio, repetir, barra de progreso táctil y scrobble.
  - Selector de calidad (MP3 320/192/128 u original).
- Creado `proxy_server.py`:
  - Sirve solo `/` e `/index.html`.
  - Reenvía `/navidrome/...` a un upstream HTTP o HTTPS configurable.
  - Streaming por bloques con `read1`, soporte de rangos y redirecciones `Location` reescritas bajo el prefijo.
  - Logs con parámetros sensibles ocultos.
  - Opciones CLI/variables de entorno y puerto por defecto `8081`.
- Añadidos `README.md`, `ESTADO_PROYECTO.md`, `CHANGELOG.md` y `.gitignore`.
- Verificado MD5 contra vectores estándar y UTF-8.
- Prueba funcional completa con mock local de Navidrome en Chromium headless.
- Proxy probado contra el Navidrome real (`ping.view` responde JSON de Navidrome 0.65.0).
- Proxy de prueba levantado en el PC en el puerto `8082` apuntando a `http://192.168.1.10:4533`.

### Rediseño de navegación

- Barra superior renovada: iconos SVG para Inicio, Álbumes, Artistas, Listas, Buscar y Ajustes, con pestaña activa resaltada en naranja.
- Reproductor con iconos SVG para aleatorio, anterior, play/pausa, siguiente, repetir y cola; botón de play circular naranja e indicador “1” en repetir pista.
### Paso a producción

- Confirmado por el usuario en el iPad: reproducción y navegación correctas.
- Añadido `DESPLIEGUE_NAS.md` con instalación en NAS, servicio `systemd` de ejemplo (puerto `8081`, upstream local `http://127.0.0.1:4533`), verificaciones y notas de seguridad.
- Actualizados `README.md` y `ESTADO_PROYECTO.md` con el estado de producción y el despliegue pendiente en NAS.
- Repositorio Git local inicializado en rama `main`; remoto `git@github.com:backward7400/navidrome-ipad3.git`.
- Repositorio publicado en GitHub con la licencia GPL-3.0 que ya existía en el commit inicial remoto; nuestra historia se rebasó encima sin sobrescribirla.
