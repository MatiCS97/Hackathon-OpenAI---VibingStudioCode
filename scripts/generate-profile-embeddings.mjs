import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

// Los perfiles son sinteticos y muchos comparten el mismo texto (rubro, especialidades,
// certificaciones, ciudad): 20000 perfiles son ~3750 textos unicos. Se embebe cada texto
// una sola vez y la cache guarda un vector por texto mas un indice perfil -> vector.
// Asi el archivo pesa ~20 MB en vez de ~195 MB y se gastan ~40 requests en vez de 20000.

const geminiModel = "gemini-embedding-001";
const embeddingDimensions = 768;
const batchSize = 100; // maximo que acepta batchEmbedContents
const decimales = 5; // recorta el archivo sin cambiar el orden de los matches
const esperaPorLimiteMs = 61_000;
const maxLimitesSeguidos = 10;
const projectRoot = process.cwd();
const profilesPath = path.join(projectRoot, "data", "profiles.json");
const embeddingsPath = path.join(projectRoot, "data", "profile-embeddings.json");

if (!process.env.GEMINI_API_KEY) {
  throw new Error("Falta GEMINI_API_KEY. Configurala en .env.local antes de generar embeddings.");
}

const profiles = JSON.parse(await readFile(profilesPath, "utf8"));
const textoPorId = new Map(profiles.map((profile) => [profile.id, textoPerfil(profile)]));
const vectorPorTexto = await cargarCacheExistente();
const textosUnicos = [...new Set(textoPorId.values())];
const pendientes = textosUnicos.filter((texto) => !vectorPorTexto.has(texto));

console.log(
  `${textosUnicos.length} textos unicos para ${profiles.length} perfiles. ` +
    `Ya en cache: ${textosUnicos.length - pendientes.length}. Faltan: ${pendientes.length}.`,
);

for (let index = 0; index < pendientes.length; index += batchSize) {
  const lote = pendientes.slice(index, index + batchSize);
  const vectores = await generarLote(lote);
  lote.forEach((texto, offset) => vectorPorTexto.set(texto, vectores[offset]));
  await guardarCache();
  console.log(`Embebidos ${Math.min(index + batchSize, pendientes.length)}/${pendientes.length} textos.`);
}

const cubiertos = await guardarCache();
console.log(`Embeddings guardados en ${embeddingsPath}: ${cubiertos}/${profiles.length} perfiles.`);

// Lee el formato nuevo (vectores + indice) y el viejo (un vector por perfil), para
// retomar sin volver a pagar lo ya generado.
async function cargarCacheExistente() {
  const porTexto = new Map();
  let cache;
  try {
    cache = JSON.parse(await readFile(embeddingsPath, "utf8"));
  } catch {
    return porTexto;
  }
  if (
    cache.provider !== "gemini" ||
    cache.model !== geminiModel ||
    cache.dimensions !== embeddingDimensions
  ) {
    return porTexto;
  }

  const pares = Array.isArray(cache.vectores)
    ? Object.entries(cache.indice ?? {}).map(([id, posicion]) => [id, cache.vectores[posicion]])
    : (cache.embeddings ?? []).map(({ id, embedding }) => [id, embedding]);

  for (const [id, vector] of pares) {
    const texto = textoPorId.get(id);
    if (texto && Array.isArray(vector) && vector.length === embeddingDimensions) {
      porTexto.set(texto, vector);
    }
  }
  return porTexto;
}

async function guardarCache() {
  const vectores = [];
  const posicionPorTexto = new Map();
  const indice = {};

  for (const profile of profiles) {
    const texto = textoPorId.get(profile.id);
    const vector = vectorPorTexto.get(texto);
    if (!vector) continue;

    if (!posicionPorTexto.has(texto)) {
      posicionPorTexto.set(texto, vectores.length);
      vectores.push(vector.map((valor) => Number(valor.toFixed(decimales))));
    }
    indice[profile.id] = posicionPorTexto.get(texto);
  }

  await writeFile(
    embeddingsPath,
    JSON.stringify({
      provider: "gemini",
      model: geminiModel,
      dimensions: embeddingDimensions,
      formato: 2,
      vectores,
      indice,
    }),
    "utf8",
  );
  return Object.keys(indice).length;
}

// Mismo pedido que embedQuery de @langchain/google-genai (mismo contenido y taskType),
// pero en lotes y sin tragarse los errores: embedDocuments devuelve [] ante un 429.
async function generarLote(textos) {
  for (let intento = 1; ; intento += 1) {
    const response = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${geminiModel}:batchEmbedContents`,
      {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-goog-api-key": process.env.GEMINI_API_KEY,
        },
        body: JSON.stringify({
          requests: textos.map((text) => ({
            model: `models/${geminiModel}`,
            content: { role: "user", parts: [{ text }] },
          })),
        }),
      },
    );

    if (response.status === 429) {
      if (intento >= maxLimitesSeguidos) {
        throw new Error(
          "Gemini sigue limitando: probablemente se agoto la cuota diaria. El checkpoint quedo guardado; volver a correr el script mas tarde.",
        );
      }
      console.log("Gemini limito el lote. Reintentando en un minuto sin perder el checkpoint.");
      await esperar(esperaPorLimiteMs);
      continue;
    }
    if (!response.ok) {
      throw new Error(`Gemini respondio ${response.status}: ${await response.text()}`);
    }

    const { embeddings } = await response.json();
    if (
      embeddings?.length !== textos.length ||
      embeddings.some((embedding) => !(embedding.values?.length >= embeddingDimensions))
    ) {
      throw new Error("Gemini devolvio un lote incompleto.");
    }
    return embeddings.map((embedding) => embedding.values.slice(0, embeddingDimensions));
  }
}

function textoPerfil(profile) {
  return [
    normalizarTexto(profile.rubro),
    profile.especialidades.map(normalizarTexto).join(", "),
    profile.certificaciones.map(normalizarTexto).join(", "),
    normalizarTexto(profile.ubicacion.ciudad),
  ].join(". ");
}

function normalizarTexto(text) {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLocaleLowerCase("es");
}

function esperar(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}
