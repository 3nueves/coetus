# Diagramas — coetus

> Los actores, el flujo y los estados. Mismo estilo que los diagramas de
> [`architecture.md`](architecture.md): ASCII en bloques de código, para que se lean
> en cualquier editor y en un diff.
>
> Fuente de verdad del comportamiento: [`proyecto-coetus.md`](proyecto-coetus.md) (el producto)
> y [`architecture.md`](architecture.md) (el estándar).

---

## 1. Los actores

```
DAVID (humano)
  │  escribe la frase · aprueba la spec · lee el estado
  ▼
┌──────────────────────────────────────────────────────────────┐
│  API · FastAPI                                    /api/v1    │
│  tasks · agents · teams · contracts · executions             │
└──────────────────────────────────────────────────────────────┘
  │
┌──────────────────────────────────────────────────────────────┐
│  el trabajo se reparte entre tres actores programáticos:     │
│  dos calculan (sin modelo) y uno solo llama al modelo        │
└──────────────────────────────────────────────────────────────┘
  │
  ├──► CLASIFICADOR ── el puerto TaskClassifier
  │       frase → tareas con perfil {hard, medium, soft} y criticidad
  │       UNA llamada al modelo  ──►  LM Studio
  │
  ├──► COMPOSICIÓN ── aritmética PURA (sin IO, sin modelo)
  │       cobertura por afinidad con descuento + convivencia
  │       8 arquetipos · 3 niveles · 8 pares · pesos  ──►  dominio
  │
  └──► CONTRATO + REGISTRO de artefactos ──► PostgreSQL
          unidades · artefactos (un dueño) · interfaces · handoff
          la propiedad se APLICA: libre → reservado → entregado

┌──────────────────────────────────────────────────────────────┐
│  EJECUCIÓN (tarea de fondo, fuera del request HTTP)          │
│  recorre el plan en orden de dependencias:                   │
│  reserva → pide al agente → escribe → verifica → entrega     │
└──────────────────────────────────────────────────────────────┘
  │
  ├──► AGENTES ── el puerto AgentRunner
  │       su unidad + sus artefactos + sus interfaces (y nada más)
  │       UNA llamada por unidad  ──►  LM Studio  ──►  ./workspace
  │
  └──► VERIFICADOR ── el puerto CriterionVerifier
          el CRITERIO es un COMANDO, no una opinión:
          código de salida 0 = pasa · otro = falla · 2 = interfaz rota
```

**Los tres puertos que hacen esto sustituible:** `TaskClassifier` (entender la frase),
`AgentRunner` (escribir el código) y `CriterionVerifier` (verificar). Son los únicos sitios
que usan red o lanzan procesos, y los únicos que se sustituyen por fakes en los tests.

---

## 2. El flujo completo

De una frase a un programa que funciona, sin diálogo entre agentes:

```
  DAVID
    │  "calculadora, sumar, restar, multiplicar y dividir"
    ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 1. CLASIFICAR      POST /api/v1/tasks                               │
│    UNA llamada al modelo → tareas con perfil {hard, medium, soft}   │
│    y criticidad (must / should / could). Confianza baja → revisión.  │
└───────────────────────────────┬─────────────────────────────────────┘
                                ▼
                          ┌───────────┐
                          │  TAREA    │  hard=astronaut
                          │  + perfil │  medium=planner
                          └─────┬─────┘  soft=philosopher
                                │
┌───────────────────────────────┴─────────────────────────────────────┐
│ 2. COMPONER        POST /api/v1/teams/compose                       │
│    Aritmética pura: cobertura por afinidad con descuento +          │
│    convivencia. Greedy, un agente por nivel, sin repetir.           │
└───────────────────────────────┬─────────────────────────────────────┘
                                ▼
                    ┌───────────────────────┐
                    │  EQUIPO + explicación │  Astronauta · Planificador · Filósofo
                    └───────────┬───────────┘
                                │
┌───────────────────────────────┴─────────────────────────────────────┐
│ 3. CONTRATAR       POST /api/v1/contracts                           │
│    Unidades con: agente dueño · artefactos (uno por unidad) ·       │
│    dependencias · CRITERIO ejecutable · interfaces.                 │
│    Unidades e interfaces quedan CONGELADAS.                         │
└───────────────────────────────┬─────────────────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 4. EJECUTAR        POST /api/v1/executions   → 202 + id             │
│    Tarea de fondo, en orden de dependencias:                        │
│                                                                     │
│      u1 ──┐                                                         │
│           ├──► u3        por unidad: reservar → pedir → escribir    │
│      u2 ──┘                            → verificar → entregar       │
└───────────────────────────────┬─────────────────────────────────────┘
                                ▼
                    ┌───────────────────────┐
                    │  HANDOFF (estado +    │  "u1 entregada por Astronauta:
                    │  línea en el contrato)│   sumar_restar.py"
                    └───────────────────────┘
```

**Lo que NO ocurre en ningún punto:** los agentes no se hablan. La coordinación es el
**estado** y el **contrato**. El contexto de cada agente lleva **solo su unidad** y las
interfaces que produce o consume.

---

## 3. El estado de un artefacto

La propiedad se **aplica** (el registro rechaza lo que no es tuyo):

```
   CONTRATO CREADO              EJECUCIÓN                    EJECUCIÓN
                                (reserva)                    (termina)
        │                           │                            │
        ▼                           ▼                            ▼
   ┌────────┐   reservar        ┌───────────┐   entregar    ┌────────────┐
   │ libre  │ ────────────────► │ reservado │ ────────────► │ entregado  │
   └────────┘                   └───────────┘               └────────────┘
        ▲                             │
        │        liberar              │  si la unidad NO se entregó
        └─────────────────────────────┘  (fallida o escalada)
```

- **Un dueño y solo uno** por artefacto (lo garantiza un `UNIQUE (contract_id, path)`).
- **Reservar** algo ajeno o ya reservado → se rechaza (409) y **no cambia ningún estado**.
- La reserva es **atómica** (`WHERE status = 'libre'`): cubre la carrera entre ejecuciones.
- **Liberar** deja el artefacto listo para otra ejecución y escribe su línea en el handoff.

---

## 4. La rectificación

Cuando el **criterio** falla, se repara **esa unidad** — y solo esa:

```
   criterio en rojo
        │
        ▼
   ┌─────────┐   mismo agente, con EL ERROR REAL en el contexto
   │   N1    │ ────────────────────────────────────────────────► ¿pasa?
   └─────────┘                                                   │
        │ no                                                     │ sí
        ▼                                                        │
   ┌─────────┐   siguiente mejor candidato del score             │
   │   N2    │ ────────────────────────────────────────────────► │
   └─────────┘                                                   │
        │ no                                                     │
        ▼                                                        │
   ┌─────────┐   recomponer la unidad (composición pura)         │
   │   N3    │ ────────────────────────────────────────────────► │
   └─────────┘                                                   │
        │ no                                                     ▼
        ▼                                                  ┌───────────┐
   ┌───────────┐    para el plan y avisa                     │ entregada │
   │ ESCALADA  │ ──► al humano (estado + motivo)             └───────────┘
   └───────────┘
```

- **Presupuesto:** 2 reintentos por unidad y un techo global de 6 por ejecución.
- **Un fallo de interfaz** (código de salida `2`) **no se reintenta**: escala directo.
- **Lo que no es el criterio no se reintenta**: un fallo del agente, un artefacto no libre o
  una dependencia no entregada se registran y se sigue.
- **Regla de oro: se repara por unidad, nunca por proyecto.** Las unidades ya entregadas no
  se vuelven a tocar. Es la respuesta al problema original: la IA que cambiaba el código en
  cada iteración y lo dejaba más ilegible.

---

## 5. Los estados

```
  ARTEFACTO    libre ──► reservado ──► entregado
                          └──────────────┴──► libre   (liberación al terminar)

  UNIDAD       pendiente ──► entregada

  EJECUCIÓN    pendiente ──► en_curso ──┬──► completada   (todo el plan entregado)
                                        ├──► fallida      (alguna unidad no se entregó)
                                        └──► escalada     (el plan se paró)

  RESULTADO    entregada · fallida · escalada
  (por unidad)

  INTENTO      original ──► n1 ──► n2 ──► n3
```

---

## 6. Dónde vive cada cosa

```
  src/coetus/
    agents/      el catálogo: quién es cada agente (8 arquetipos, 3 niveles)
    tasks/       la tarea: perfil requerido, criticidad y el clasificador
    teams/       la composición: afinidad, pesos, grafo y puntuación  ← PURO
    execution/   el contrato, el registro, la ejecución y la rectificación
    shared/      el kernel: excepciones, eventos, bus, base de datos y logger

  ./workspace/   lo que escriben los agentes (bind mount: tu disco)
```
