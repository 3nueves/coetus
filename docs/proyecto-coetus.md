# Coetus — orquestador de equipos de agentes

> **Estado:** diseño cerrado (2026-12-14). Los **6 pasos están cerrados**.
> **Nombre decidido: Coetus** (latín, «los elegidos juntos»; comparte raíz con eklegein).
> **Repo:** `/Users/davidmoyalopez/git/github/3ozone/coetus` (este documento vive ahí).

---

## 1. La idea, en una frase

Un **gestor de equipos de agentes**: dada una tarea, decide qué agentes (por su arquetipo) la hacen mejor, les da el contexto y los coordina para que **no se pisen** y **rectifiquen** cuando haga falta.

La idea se toma de **eklegein**: arquetipos con tres niveles (`hard`, `medium`, `soft`), grafo de relaciones entre arquetipos, pesos de afinidad y formación de equipos.

---

## 2. El problema que queremos resolver

Trabajar con IA en un programa que crece **sin que el código se degrade ni se pierda el contexto**.

En palabras del propio David (historia del Bloque 3 de la serie): la IA no entendía todo el contexto del programa, solucionaba una parte y generaba otro problema, y **en cada iteración el código quedaba más ilegible**.

**Para quién:** pendiente de confirmar (¿para uso propio, o como producto?).

---

## 3. Decisiones tomadas

1. **Competimos de frente.** No seguimos el estándar (A2A / MCP). Consecuencia asumida: la comunicación y el contexto son nuestros de punta a punta, y nuestros agentes hablarán solo entre ellos, no con el ecosistema.
2. **Ultra fácil de usar.** La promesa es: *escribes la tarea en una frase; el sistema deduce el equipo, lo explica y lo pone a trabajar*. **Cero declaración**: el usuario nunca elige arquetipos ni roles a mano.
3. **Regla de oro del diseño:** *el modelo decide **el qué**; el software decide **el cómo***.
4. **Cero diálogo entre agentes.** La coordinación se hace con **estado** (reservas / locks), no con conversación. Es la mayor fuente de ahorro.
5. **Ahorro máximo** en uso de agentes.

---

## 4. Paso 1 (cerrado): el arranque

### 4.1 La promesa

> Escribes la tarea en una frase. **Todo el arranque es un programa**: deduce el perfil, compone el equipo y lo explica **sin gastar un token**. El LLM entra solo a escribir el código.

El momento de uso: **un cuadro de texto y un botón**. Nada más en la primera pantalla. El tablero de equipos es la pantalla 2.

### 4.2 Mapa de coste

| Paso | ¿LLM? | Cómo |
|---|---|---|
| Entender la frase → perfil de tarea | **Sí** (una llamada pequeña) | Salida JSON; embeddings locales como alternativa |
| Descomponer la frase en tareas | **Sí** (la misma llamada) | «login con Google y recuperar contraseña» son dos tareas |
| Componer el equipo | **No** | Aritmética: afinidad + matching |
| Explicar el «por qué» | **No** | Plantilla con los números del score |
| Repartir y **no pisarse** | **No** | Lock + registro de artefactos (patrón de cts-api) |
| Pasar el contexto | **No** | Ficheros y contratos, **no conversación** |
| Escribir el código | **Sí** | Único gasto irreducible |

### 4.3 El flujo, todo programa

1. El usuario escribe la frase.
2. `perfil_tarea = clasificar(frase)` → perfil + confianza.
3. `equipo = matching(agentes, perfil_tarea, criticidad)` → puro Python.
4. Se crea el **contrato**: artefactos con dueño único + orden de dependencias.
5. Cada agente recibe **su unidad + el contrato**, reserva sus ficheros y escribe. Nadie habla.
6. Si dos piden el mismo fichero → el registro bloquea y encola (reparación programática).
7. Rectificar: lo detecta un **verificador** (tests, linter, contrato), no un agente discutiendo.

### 4.4 Dónde sí vale un modelo (y dónde no)

**Sí: clasificar la frase → perfil.** Es el punto de mayor apalancamiento: un error aquí se multiplica (perfil mal → equipo mal → todo cae). El software puro tiene techo en:

- **Vocabulario abierto**: «monta el login» = «haz que la gente pueda entrar».
- **Negación**: «arregla el email, **pero no toques la BD**».
- **Alcance implícito**: «arregla el bug del email» ¿parche o refactor?
- **Criticidad**: no está en el texto, está en el contexto («esto es para el cliente mañana»).
- **Descomposición**: una frase puede contener varias tareas, con perfiles distintos.

**No:**

- **La composición**: un modelo aquí es *peor* (no determinista, no reproducible, no auditable). Es aritmética.
- **La explicación**: el modelo **alucinaría** razones que no son las del score.
- **El lock**: determinista, siempre.

### 4.5 La cuenta que lo decide

El clasificador es un prompt de ~300 tokens y una respuesta de ~100: **céntimos por tarea**. La ejecución son miles de tokens **por agente**. Ahorrar en el clasificador es **falso ahorro**: pagas céntimos para arriesgar todo el reparto.

### 4.6 Red de seguridad del clasificador

1. **Modelo pequeño** (no el caro), salida **JSON**, **una llamada por tarea**.
2. Coste cero estricto: **embeddings locales** + modelo pequeño **solo si la confianza es baja**.
3. **El humano desempata**: si el modelo duda, dos opciones y un clic.

---

## 5. Paso 2 (cerrado): el perfil de la tarea y su peso

### 5.1 El perfil

Tres arquetipos con nivel, **mismo formato que un agente** (así la afinidad sale gratis):

- `hard` — sin esto la tarea **no se puede** hacer.
- `medium` — ayuda mucho.
- `soft` — suma.

### 5.2 El peso: dos cosas separadas, nunca un número

- **Criticidad** = **impacto** (cuánto importa esta tarea en el objetivo), expresada en **Must / Should / Could**. **Multiplica** el score. El número exacto se fija en el paso 3.
- **Nivel de exigencia** (`hard`/`medium`/`soft`): es el **eje** de afinidad.

El **esfuerzo** no entra: no debería elegir equipo.

### 5.3 Salida del clasificador

Una llamada, y devuelve una **lista** de tareas (no una):

```json
{ "tareas": [
  { "titulo": "Registro de usuario",
    "perfil": { "hard": "astronaut", "medium": "planner", "soft": "symbolist" },
    "criticidad": "Must",
    "confianza": 0.9,
    "depende_de": [] }
] }
```

### 5.4 Decisiones

1. **Criticidad = impacto** (no esfuerzo).
2. **Cero declaración por defecto**, con **modo experto** opcional (elegir los tres arquetipos a mano).
3. **No interrumpe:** decide solo y te enseña el perfil junto al equipo; si no te gusta, lo corriges **en un clic**. Cada corrección es un **ejemplo etiquetado**, que alimenta al clasificador entrenado del paso 1.

---

## 6. Paso 3 (cerrado): la composición

### 6.1 Dos puntuaciones, no una

- **Encaje tarea ↔ agente** (nuevo): ¿este agente cubre lo que la tarea pide?
- **Convivencia agente ↔ agente** (lo de eklegein): ¿se complementan entre ellos?

Hacen falta **las dos**: un equipo de clones encaja perfecto con la tarea y se pisa todo el rato.

### 6.2 Cobertura: afinidad con descuento

El arquetipo exacto puntúa **1,0**. Un arquetipo **relacionado** (según el grafo de eklegein) también vale, con **peso menor**. Así no te quedas sin candidatos cuando el arquetipo exacto no está disponible.

### 6.3 El score

- **Asignación**: `encaje × criticidad`.
- **Equipo**: cobertura de los tres niveles + convivencia (media por pares).

### 6.4 Dos modos, un motor

- **Local**: una tarea → el equipo, ahora.
- **Global**: el mismo greedy en bucle sobre todas las tareas, reservando agentes por el camino.

**El global es el local en bucle.** Orden del reparto global:

1. **Criticidad** (Must → Should → Could).
2. **Dependencias** (`depende_de`): lo que otros esperan, antes.
3. **Lo más restringido primero**: la tarea con menos candidatos.

### 6.5 Exclusiva o clonar

En global, un mismo agente puede ser el ideal para dos tareas:

- **Exclusiva** (por defecto): un agente, una tarea. Menos agentes, **más barato**.
- **Clonar el perfil**: si está ocupado, se instancia otro igual. Mejor calidad, **más caro**.

Regla: **exclusiva por defecto; clonar solo si la tarea es `Must` y no hay nadie libre.**

Nota: los agentes **no escasean**. El límite no es la disponibilidad, es el **dinero**.

### 6.6 Algoritmo y explicación

**Greedy con reparación** (base → completar → repartir, como cts-api). El húngaro solo si aparece un caso donde el greedy elija claramente mal.

La **explicación** es una plantilla con los números reales del score: *«hard-hard con el planner: 1,0; criticidad Must»*. Cero tokens.

---

## 7. Paso 4 (cerrado): el contrato

### 7.1 La unidad de propiedad: el artefacto

Cada artefacto (fichero, módulo, test, doc) tiene **un dueño y solo uno** en cada momento. Estados calcados del lock de cts-api: `libre → reservado → entregado`.

### 7.2 El contrato es un fichero

Lo crea el **orquestador, programáticamente**, antes de que nadie trabaje:

```json
{
  "tarea": "Registro de usuario",
  "equipo": ["astronaut", "planner"],
  "unidades": [
    { "id": "u1", "titulo": "Entidad User",
      "agente": "astronaut",
      "artefactos": ["src/auth/domain/entities.py"],
      "depende_de": [],
      "criterio": "test de password_hash en verde" }
  ],
  "interfaces": [
    { "firma": "create_user(email, password) -> UserId", "produce": "u1", "consume": "u2" }
  ]
}
```

### 7.3 El contexto viaja por el contrato, no por conversación

Cada agente recibe **su unidad + el contrato + las interfaces que toca**. No el repo entero, no lo que dicen los otros. Barato y sin divergencia.

### 7.4 Un solo escritor, muchos lectores

El contrato lo edita **solo el orquestador**; todos lo leen. Así no hay carrera por el contrato y no hace falta bloquearlo.

### 7.5 La propiedad se **aplica**, no se pide

Si un agente intenta escribir un artefacto que no es suyo, **el registro lo rechaza**. No es un «por favor, no lo toques»: es un permiso.

### 7.6 Las interfaces: el único sitio donde hay que hablar

- **Declarada** (por defecto): el contrato la fija de antemano → **cero diálogo**.
- **Puntual**: una llamada al modelo propone la firma y **el humano valida**.
- **Secuencial**: B no empieza hasta que A entrega. Cero diálogo, pero más lento.

### 7.7 El handoff

Cuando A termina, sus artefactos cambian de dueño: **cambio de estado + una línea en el contrato**, no un mensaje.

### 7.8 Decisiones

1. Las interfaces las declara **el contrato**; si falta, **una llamada puntual + validación humana**.
2. **Handoff en paralelo** por defecto; secuencial solo si la interfaz no se puede declarar antes.
3. Un agente **no escribe fuera de sus artefactos**. Los compartidos (CHANGELOG, índices) tienen **dueño único** o **regla de append**.

---

## 8. Paso 5 (cerrado): la rectificación

### 8.1 «Pisarse» desaparece como categoría

Con la propiedad **aplicada** (paso 4), dos agentes no pueden pisarse. Quedan **fallos verificables**:

- **Criterio en rojo**: la unidad no cumple su `criterio`.
- **Interfaz rota**: A entregó una firma distinta de la declarada.
- **Dependencia bloqueada**: B no puede seguir hasta que A entregue.
- **Nadie cubre el `hard`**: no falla la unidad, falla la **composición**.
- **Bucle**: el agente reintenta y falla igual.

### 8.2 Detectar es programático

El `criterio` de cada unidad se escribe como algo **ejecutable**: un comando que sale 0 o no. No es la opinión de un agente. Encaja con el flujo SDD (criterios de aceptación) y con el banco de preguntas del `inference-service`.

### 8.3 Reparar en tres niveles, de barato a caro

- **N1 — reintento con más contexto**: mismo agente, y se le pasa **el error real** (el log). Barato.
- **N2 — cambio de agente**: cubre la unidad el siguiente mejor candidato del score. **Recalcular, no rehacer.**
- **N3 — recomponer**: si nadie cubre el `hard`, se recompone **esa unidad**, no el proyecto.
- **Escalada**: si falla una **interfaz**, es el único caso que necesita una decisión → al humano.

### 8.4 Regla de oro

**Se repara por unidad, nunca por proyecto.** No se tira el trabajo bueno. Es la respuesta directa al problema original: la IA cambiaba el código en cada iteración y lo hacía más ilegible.

### 8.5 Presupuesto

**2 reintentos** por unidad y un techo de coste global. Al agotarse: **para y avisa** con el estado y el motivo. Nunca se queda en bucle gastando.

### 8.6 Decisiones

1. El `criterio` es un **comando ejecutable**.
2. **2 reintentos** antes de escalar.
3. Escala **a David**, con el estado y el motivo.

---

## 9. Qué reutilizamos de eklegein

| eklegein | Aquí |
|---|---|
| Arquetipo (hard/medium/soft) | **Perfil**: rol (primario), estilo (secundario), tono (terciario) |
| Test de 11 preguntas | **Clasificador** de la frase (con modelo) |
| `archetypes_relations` | **Grafo de complementariedad** entre perfiles |
| Pesos de afinidad | Los mismos: hard-hard 1,0; hard-medium 0,75; hard-soft y medium-medium 0,5; medium-soft y soft-soft 0,25 |
| Afinidad de equipo (media por pares ×100) | Puntuación de la composición |
| Las 3 fases de cts-api | **Composición**: base → completar → repartir |
| Lock `Finding → Processing → Standby` | **Reservas** para no pisarse |

**Detalle técnico clave:** `calculate_pair_affinity(perfil_a, perfil_b)` **no sabe de usuarios**: recibe dos diccionarios `{hard, medium, soft}`. Es simétrica y agnóstica, así que

```
afinidad(agente, tarea) = calculate_pair_affinity(perfil_agente, perfil_tarea) × criticidad_tarea
```

sale **gratis**: no hay que reescribir el cálculo.

**Matiz importante:** una tarea **no tiene personalidad, tiene necesidades**. El agente sí tiene personalidad (capacidades). Por eso el de la tarea se llama **perfil requerido**, y lo que se mide es **encaje necesidad ↔ capacidad**.

**Dos semánticas, dos tablas** (no fundirlas):

- `relaciones entre arquetipos` → para formar **equipos** (complementariedad).
- `cobertura tarea → arquetipo` → para **asignar** (encaje).

---

## 10. Qué NO resuelve eklegein (hay que construirlo)

- **Descomponer** la tarea en unidades de trabajo.
- **Asignar** cada unidad a un agente (eklegein asigna personas a equipos, no trabajo a personas).
- **El contrato** entre agentes para entenderse.
- **La propiedad** de ficheros/artefactos, para no pisarse.
- **La detección de conflicto y la rectificación.**
- **La ejecución**: eklegein nunca ejecuta; solo escribe `Team` en DGraph.

En corto: eklegein es el **módulo del «quién»** (composición). Falta el «qué y cómo» (orquestación y ejecución), que es la mayor parte.

---

## 11. Competencia (resumen)

| Capa | Quién manda | Estado |
|---|---|---|
| **Protocolo** | **A2A** (Linux Foundation / Agentic AI Foundation, v1.0, 6 SDKs, 170+ partners) + **MCP** para herramientas | Ya es estándar. No es nuestro terreno. |
| **Frameworks** | **CrewAI** (Crews + Flows; «task delegation based on agent capabilities»), AutoGen/Agent Framework, LangGraph, OpenAI Agents SDK, Google ADK, MetaGPT/ChatDev | Muy poblado |
| **Descubrimiento** | **Agent Cards** de A2A: «clients parse it to decide whether an agent fits a task» | Existe, pero decide el cliente con metadatos declarados |

**El hueco:** nadie compone el equipo por **encaje puntuado + grafo de afinidad + reparación**. CrewAI fija los roles a mano; A2A deja la decisión al cliente. El foso es **fino**: CrewAI ya dice «delegación basada en capacidades».

**Aviso:** A2A mantiene a los agentes **opacos a propósito** («without needing to share internal memory»). Nuestro «facilitar el contexto» va en dirección contraria al estándar; tendrá que ir **por encima** del protocolo.

**Fuentes:** `a2a-protocol.org` (v1.0, Agent Cards, key concepts) y `docs.crewai.com` (Crews/Flows).

---

## 12. Pasos pendientes

| Paso | Qué |
|---|---|
| ~~2~~ | ~~El perfil de la tarea y su peso (el clasificador)~~ — **cerrado** |
| ~~3~~ | ~~La composición: grafo, pesos, score y explicación~~ — **cerrado** |
| ~~4~~ | ~~El contrato: cómo no se pisan~~ — **cerrado** |
| ~~5~~ | ~~La rectificación: detectar el choque y repararlo~~ — **cerrado** |
| **6** | **El mínimo viable: qué se construye primero y cómo se mide** |

---

## 13. Preguntas abiertas

- **¿Para quién?** ¿Uso propio o producto para otros?
- **¿Qué taxonomía de arquetipos?** Los 8 de eklegein (`creative, symbolist, astronaut, revolutionary, planner, dreambuilder, philosopher, futurist`), que son propios y no están validados, o una estándar (p. ej. roles de equipo de Belbin, o Big Five).
- **¿Producto completo o capa?** ¿El compositor que se enchufa a otros frameworks, o el gestor completo?
- **Nombre** del proyecto.
