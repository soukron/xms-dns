# Changelog

## Unreleased

### CLI

- **`ddclient`**: nuevo subcomando para mantener un registro A apuntando a la IP pública actual (estilo dyndns). Obtiene la IP desde un endpoint checkip (`XMS_DDNS_CHECKIP_URL`, por defecto `https://ifconfig.me/ip`) y hace upsert del registro. Idempotente: si la IP no cambió, reporta `unchanged` sin delete+create. Autenticación: el mismo flujo que el resto de comandos (`xms-dns login` / auth cache).

## 0.2.5 — 2026-08-08

### CLI / biblioteca

- `create` / `upsert` de **CNAME**: si el destino no termina en `.`, se añade automáticamente (p. ej. `ingress-1.example.tld` → `ingress-1.example.tld.`).

## 0.2.4 — 2026-07-11

### Servidor (`xms-dns-server`)

- **`GET /health`**: JSON de estado; comprueba conectividad con `XMS_BASE_URL` (2xx/3xx, p. ej. 302 al login, cuentan como OK). Responde **503** si XMS no es alcanzable.
- Probe con cabeceras de navegador (`User-Agent`, etc.): el panel XMS cierra la conexión sin ellas.
- Variable opcional `XMS_HEALTH_TIMEOUT` (segundos, por defecto 5).

### Documentación

- README: endpoint `/health`.

## 0.2.3 — 2026-07-11

### Servidor (`xms-dns-server`)

- **checkip** en navegador: con `Accept: text/html`, la raíz muestra una página HTML al estilo [ifconfig.me](https://ifconfig.me/) (tabla de conexión, IP destacada, ejemplos CLI). `curl` y clientes API siguen recibiendo texto plano.
- `/all.json` omite claves sin valor (p. ej. `referer`, `keep_alive`); `/all` en texto sigue listando todos los campos.
- Ejemplos CLI en la página HTML sin protocolo (`curl checkip.example.test/ip`).

### Documentación

- README: página HTML de checkip, checkip en HTTP y HTTPS vía Traefik.

## 0.2.2 — 2026-07-11

### Servidor (`xms-dns-server`)

- **checkip** ampliado con API compatible [ifconfig.me](https://ifconfig.me/): `/checkip/ip`, `/ua`, `/lang`, `/encoding`, `/mime`, `/charset`, `/forwarded`, `/all`, `/all.json`
- Access log unificado (formato uvicorn): IP real del cliente con `XMS_TRUST_PROXY=1`; resultado dyndns2 en la misma línea (`good`, `badauth`, …)
- Logs sin credenciales: no se registra el login XMS en peticiones `/nic/update`

### Documentación

- README: `version` / `whoami`, checkip, access log, Synology, despliegue Traefik con host `checkip.*`

## 0.2.1 — 2026-07-10

### CLI (`xms-dns`)

- `version`: muestra la versión instalada del paquete
- `whoami`: muestra `xms_base_url` y `xms_login` cargados desde entorno/config, y si la sesión cacheada sigue siendo válida (`session_valid`: yes/no)

## 0.1.1 — 2026-07-10

### CI / publicación

- GitHub Actions: tests en push/PR a `main` (Python 3.9, 3.11, 3.12)
- Publicación automática en PyPI al pushear un tag `v*` (Trusted Publishing)
- Versión del paquete derivada del tag git (`hatch-vcs`); ya no hace falta editar `pyproject.toml`

## 0.1.0 — 2026-07-10

Primera versión publicada.

### CLI (`xms-dns`)

- Login con sesión cacheada en `~/.cache/xms-dns/auth.cache`
- Comandos: `login`, `domains`, `list`, `create`, `delete`, `upsert`
- Salida en `table`, `csv`, `json` o `yaml`
- Modos `-v` / `--debug` para trazas HTTP

### Biblioteca

- `XmsClient` para autenticación y gestión de registros DNS en el panel XMS
- Soporte de dominios, listado de zona y upsert (delete+create cuando cambia el valor)



### Servidor (`xms-dns-server`)

- dyndns2: `GET /nic/update` con Basic auth (credenciales XMS)
- checkip: `GET /checkip` (+ `?format=pfsense`)
- Registros **A**, **AAAA** y **TXT**
- Cache de sesión por usuario en `~/.cache/xms-dns/server/`
- Re-login automático si expira la cookie



### Instalación

```bash
pip install xms-dns
```

