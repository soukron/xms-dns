# Changelog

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

