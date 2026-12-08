# TECH RADAR — starter web

Web oscura responsive para seguir IA, Android Developers, IA + Android, iOS Developers e iOS + IA.

## Qué incluye
- `index.html`: interfaz con filtros y buscador.
- `feed.json`: datos que consume la web.
- `sources.json`: fuentes RSS iniciales de OpenAI/IA, Android, Apple Developer, Swift y Apple Machine Learning que puedes editar.
- `scripts/update_feed.py`: recopilador RSS básico; conserva artículos recientes y evita duplicados por título.
- `.github/workflows/update.yml`: ejecución automática diaria mediante GitHub Actions.

## Publicación mediante enlace (GitHub Pages)
1. Crea un repositorio público en GitHub y sube el contenido de esta carpeta.
2. En Settings → Pages, selecciona desplegar desde la rama principal y la carpeta raíz.
3. En Actions, comprueba que el flujo `Update TECH RADAR feed` está habilitado.
4. Abre la URL de GitHub Pages que GitHub te asigne.

## Importante
Esta plantilla es un punto de partida listo para personalizar, no una web ya publicada. La automatización de ChatGPT puede enviarte el briefing diario en esta conversación; el flujo GitHub Actions actualiza el archivo RSS del sitio una vez publicado y habilitado. El recopilador no genera resúmenes con IA: muestra extractos RSS y enlaces originales. Para resúmenes en español con explicación técnica habría que añadir un proveedor de IA y guardar su clave como secreto del repositorio (nunca en el HTML).
Los endpoints RSS pueden cambiar o dejar de estar disponibles; revisa `sources.json` si una fuente falla. GitHub Actions usa UTC y el horario de ejecución puede variar; cron 06:15 UTC equivale aproximadamente a 07:15 en invierno y 08:15 en verano peninsular.
