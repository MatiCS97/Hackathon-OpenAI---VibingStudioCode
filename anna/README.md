# ServicIA para Anna

ServicIA como Anna App: el usuario cuenta un problema de su casa o que necesita un
profesional y la app devuelve el diagnóstico, un costo y tiempo estimados y qué
profesional conviene, explicando por qué.

- `servicia-executa/`: la Executa (plugin stdio JSON-RPC) que llama a la API de ServicIA.
- `app/`: manifest de la Anna App y logo.

Hecho por Vibing Studio Code (`@vibingstudiocode` en Anna).

## Qué hace y qué no

- Diagnostica a partir del texto del usuario: rubro, especialidad, urgencia y
  certificaciones necesarias.
- Estima un rango de costo en guaraníes (PYG) y las horas de trabajo. Es orientativo,
  no es una cotización.
- Recomienda profesionales y explica por qué. **Los perfiles de la versión actual son
  sintéticos (datos de demostración), no personas ni contactos reales.** Sirven para
  ver qué tipo de profesional buscar.
- No contrata, no agenda y no cobra nada.

## Privacy

Qué datos se usan y adónde van cuando se usa ServicIA desde Anna:

- **Texto del problema.** La Executa lo envía a la API de ServicIA
  (`hackathon-open-ai-vibing-studio-cod.vercel.app`, alojada en Vercel). La API lo manda
  al proveedor de IA configurado en el servidor (Anthropic, OpenAI, Google Gemini u
  OpenRouter) para generar el diagnóstico. En modo completo también se usa Google Gemini
  para embeddings y la búsqueda web del proveedor.
- **Ubicación (opcional).** Solo si el usuario la comparte: latitud y longitud para
  ordenar profesionales por cercanía. No se guarda.
- **Qué se guarda.** ServicIA no tiene cuentas ni base de datos de usuarios. Los
  diagnósticos quedan en una caché en memoria hasta 10 minutos para no repetir la misma
  consulta, y no se escriben en disco. Los logs del servidor registran proveedor, modelo
  y cantidad de tokens, sin el texto del usuario. Vercel puede registrar datos técnicos
  de la petición (como la IP) según sus propias políticas.
- **Límites de uso.** La API aplica un límite por IP para evitar abusos.
- **Terceros.** Los proveedores de IA procesan el texto según sus términos de API.
  ServicIA no vende ni comparte datos con fines publicitarios.

Para pedir información o borrar algo, abrir un issue en
<https://github.com/MatiCS97/Hackathon-OpenAI---VibingStudioCode/issues>.

## Support

Reportar errores o preguntas en
<https://github.com/MatiCS97/Hackathon-OpenAI---VibingStudioCode/issues>.
