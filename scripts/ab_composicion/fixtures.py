"""Las fixtures del experimento: el catálogo de agentes, las tareas y sus criterios.

Los datos son puros (sin IO): el catálogo con perfiles fijos y las seis tareas con sus
unidades, artefactos, dependencias, interfaces y la barra común. El agente de cada unidad
no se declara aquí: lo pone la composición real del producto.
"""
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

from coetus.agents.domain.entities.agent import Agent
from coetus.agents.domain.entities.agent_profile import AgentProfile
from coetus.agents.domain.value_objects.archetype import Archetype
from coetus.tasks.domain.value_objects.criticity import Criticity
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile

FIXTURES_VERSION = "1"
CATALOG_CREATED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)

WORKSPACE_PATH_RULE = (
    "Escribe EXACTAMENTE los ficheros de la lista, con esas rutas tal cual: son relativas a la "
    "raíz del workspace y no llevan ninguna carpeta delante (nada de src/, ni de subcarpetas). "
    "Cualquier otra ruta se rechaza y la ejecución falla."
)


def with_path_rule(title: str, artifacts: Sequence[str]) -> str:
    """El título de una unidad con la regla de rutas explícita: la misma en los dos modos."""
    return f"{title} Ficheros exactos: {', '.join(artifacts)}. {WORKSPACE_PATH_RULE}"


class UnknownTaskError(Exception):
    """Se pide una tarea que no está en las fixtures del experimento."""

    def __init__(self, unknown: Sequence[str], available: Sequence[str]) -> None:
        self.unknown = tuple(unknown)
        self.available = tuple(available)
        super().__init__(
            f"tarea desconocida: {', '.join(self.unknown)}. Hay: {', '.join(self.available)}"
        )


class MissingLevelError(Exception):
    """La composición de una tarea no cubre el nivel que declara una de sus unidades."""

    def __init__(self, task_id: str, level: str) -> None:
        self.task_id = task_id
        self.level = level
        subject = f"la tarea {task_id}" if task_id else "la tarea"
        super().__init__(f"la composición de {subject} no cubre el nivel {level}")


@dataclass(frozen=True)
class UnitFixture:
    """Una unidad del contrato del experimento: su nivel, sus ficheros y su criterio."""

    id: str
    title: str
    level: str
    artifacts: tuple[str, ...]
    depends_on: tuple[str, ...]
    criterion: str


@dataclass(frozen=True)
class InterfaceFixture:
    """Una interfaz declarada entre dos unidades del experimento."""

    signature: str
    produces: str
    consumes: str
    artifact: str


@dataclass(frozen=True)
class TaskFixture:
    """Una tarea del experimento: lo que se le pide, su equipo esperado y su barra común."""

    id: str
    title: str
    difficulty: str
    statement: str
    required_profile: RequiredProfile
    criticity: Criticity
    units: tuple[UnitFixture, ...]
    interfaces: tuple[InterfaceFixture, ...]
    criteria: tuple[str, ...]
    size: str = "pequena"

    @property
    def files(self) -> tuple[str, ...]:
        """Todos los ficheros de la tarea: la unión de los artefactos de sus unidades."""
        paths: list[str] = []
        for unit in self.units:
            for artifact in unit.artifacts:
                if artifact not in paths:
                    paths.append(artifact)
        return tuple(paths)

    @property
    def criterion_text(self) -> str:
        """La barra común en texto: lo que el modo de un solo agente ve como criterio."""
        return " && ".join(self.criteria)


def _agent(agent_id: str, name: str, hard: str, medium: str, soft: str) -> Agent:
    """Crea un agente del catálogo del experimento con su perfil fijo."""
    return Agent(
        id=agent_id,
        name=name,
        profile=AgentProfile(
            hard=Archetype(hard),
            medium=Archetype(medium),
            soft=Archetype(soft),
        ),
        created_at=CATALOG_CREATED_AT,
        updated_at=CATALOG_CREATED_AT,
    )


CATALOG: tuple[Agent, ...] = (
    _agent("ag-1", "Planificador", "planner", "creative", "astronaut"),
    _agent("ag-2", "Creativo", "creative", "planner", "symbolist"),
    _agent("ag-3", "Astronauta", "astronaut", "philosopher", "creative"),
    _agent("ag-4", "Revolucionario", "revolutionary", "symbolist", "dreambuilder"),
    _agent("ag-5", "Futurista", "futurist", "philosopher", "dreambuilder"),
    _agent("ag-6", "Simbolista", "symbolist", "planner", "creative"),
)


def _profile(hard: str, medium: str, soft: str) -> RequiredProfile:
    """Crea el perfil requerido de una tarea del experimento."""
    return RequiredProfile(
        hard=Archetype(hard),
        medium=Archetype(medium),
        soft=Archetype(soft),
    )


SUMA = TaskFixture(
    id="suma",
    title="Suma",
    difficulty="trivial",
    statement=(
        "Escribe `sumar.py` con una función `sumar(a, b)` que devuelva la suma de dos números."
    ),
    required_profile=_profile("planner", "creative", "astronaut"),
    criticity=Criticity("could"),
    units=(
        UnitFixture(
            id="u1",
            title="La función de suma",
            level="hard",
            artifacts=("sumar.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; '
                'assert sumar(-1, 1) == 0"'
            ),
        ),
    ),
    interfaces=(),
    criteria=(
        'python3 -c "from sumar import sumar; assert sumar(2, 3) == 5; '
        'assert sumar(-1, 1) == 0"',
    ),
)

CALCULADORA = TaskFixture(
    id="calculadora",
    title="Calculadora",
    difficulty="facil",
    statement=(
        "Escribe una calculadora en tres ficheros: `sumar_restar.py` (sumar, restar), "
        "`multiplicar_dividir.py` (multiplicar, dividir) y `calculadora.py`, que reexporte "
        "las cuatro funciones."
    ),
    required_profile=_profile("planner", "creative", "symbolist"),
    criticity=Criticity("should"),
    units=(
        UnitFixture(
            id="u1",
            title="Sumar y restar",
            level="hard",
            artifacts=("sumar_restar.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from sumar_restar import sumar, restar; assert sumar(2, 3) == 5; '
                'assert restar(5, 2) == 3"'
            ),
        ),
        UnitFixture(
            id="u2",
            title="Multiplicar y dividir",
            level="medium",
            artifacts=("multiplicar_dividir.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from multiplicar_dividir import multiplicar, dividir; '
                'assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"'
            ),
        ),
        UnitFixture(
            id="u3",
            title="La calculadora que reexporta",
            level="soft",
            artifacts=("calculadora.py",),
            depends_on=("u1", "u2"),
            criterion=(
                'python3 -c "from calculadora import sumar, restar, multiplicar, dividir; '
                'assert sumar(2, 3) == 5; assert restar(5, 2) == 3; '
                'assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"'
            ),
        ),
    ),
    interfaces=(
        InterfaceFixture(
            signature="sumar(a, b) -> int",
            produces="u1",
            consumes="u3",
            artifact="sumar_restar.py",
        ),
        InterfaceFixture(
            signature="multiplicar(a, b) -> int",
            produces="u2",
            consumes="u3",
            artifact="multiplicar_dividir.py",
        ),
    ),
    criteria=(
        'python3 -c "from calculadora import sumar, restar, multiplicar, dividir; '
        'assert sumar(2, 3) == 5; assert restar(5, 2) == 3; '
        'assert multiplicar(3, 4) == 12; assert dividir(8, 2) == 4"',
    ),
)

IBAN = TaskFixture(
    id="iban",
    title="IBAN",
    difficulty="media",
    statement=(
        "Escribe `iban.py` con `normalizar_iban(iban)` (quita espacios y pasa a mayúsculas) "
        "e `iban_valido(iban)` (valida el dígito de control con el módulo 97)."
    ),
    required_profile=_profile("planner", "philosopher", "creative"),
    criticity=Criticity("should"),
    units=(
        UnitFixture(
            id="u1",
            title="Normalizar y validar el IBAN",
            level="hard",
            artifacts=("iban.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from iban import normalizar_iban; '
                "assert normalizar_iban('es91 2100 0418 4502 0005 1332') == "
                "'ES9121000418450200051332'\""
            ),
        ),
    ),
    interfaces=(),
    criteria=(
        'python3 -c "from iban import normalizar_iban; '
        "assert normalizar_iban('es91 2100 0418 4502 0005 1332') == "
        "'ES9121000418450200051332'\"",
        'python3 -c "from iban import iban_valido; '
        "assert iban_valido('ES9121000418450200051332'); "
        "assert not iban_valido('ES9121000418450200051333')\"",
    ),
)

NOTAS = TaskFixture(
    id="notas",
    title="Notas",
    difficulty="media",
    statement=(
        "Escribe `estadisticas.py` con `media(notas)` y `mediana(notas)`, e `informe.py` con "
        "`resumen(notas)`, que devuelva un texto con la media y la mediana."
    ),
    required_profile=_profile("creative", "planner", "astronaut"),
    criticity=Criticity("should"),
    units=(
        UnitFixture(
            id="u1",
            title="La media y la mediana",
            level="hard",
            artifacts=("estadisticas.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from estadisticas import media, mediana; '
                'assert media([5, 7, 9]) == 7; assert mediana([5, 7, 9]) == 7"'
            ),
        ),
        UnitFixture(
            id="u2",
            title="El informe con la media y la mediana",
            level="medium",
            artifacts=("informe.py",),
            depends_on=("u1",),
            criterion=(
                'python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); '
                "assert '7' in texto and '7.0' in texto\""
            ),
        ),
    ),
    interfaces=(
        InterfaceFixture(
            signature="media(notas) -> float",
            produces="u1",
            consumes="u2",
            artifact="estadisticas.py",
        ),
    ),
    criteria=(
        'python3 -c "from informe import resumen; texto = resumen([5, 7, 9]); '
        "assert '7' in texto and '7.0' in texto\"",
    ),
)

LOGIN = TaskFixture(
    id="login",
    title="Login",
    difficulty="dificil",
    statement=(
        "Escribe `auth.py` con `hash_password(password)` (hash con sal), "
        "`verify_password(password, hash)` y `register(usuarios, email, password)`, que rechace "
        "contraseñas de menos de 8 caracteres y correos repetidos."
    ),
    required_profile=_profile("revolutionary", "symbolist", "dreambuilder"),
    criticity=Criticity("must"),
    units=(
        UnitFixture(
            id="u1",
            title="El registro y la verificación",
            level="hard",
            artifacts=("auth.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from auth import hash_password, verify_password, register; '
                "h = hash_password('secreta123'); assert h != 'secreta123'; "
                "assert verify_password('secreta123', h); assert not verify_password('otra', h); "
                "usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False\""
            ),
        ),
    ),
    interfaces=(),
    criteria=(
        'python3 -c "from auth import hash_password, verify_password, register; '
        "h = hash_password('secreta123'); assert h != 'secreta123'; "
        "assert verify_password('secreta123', h); assert not verify_password('otra', h); "
        "usuarios = {}; assert register(usuarios, 'a@b.c', 'corta') is False\"",
    ),
)

CSV = TaskFixture(
    id="csv",
    title="CSV",
    difficulty="dificil",
    statement=(
        "Escribe `parser.py` con `leer_csv(texto)` (cabecera y filas como diccionarios), "
        "`agregado.py` con `sumar_por(filas, columna)` y `render.py` con `render(agregado)`, "
        "que devuelva el agregado ordenado de mayor a menor."
    ),
    required_profile=_profile("astronaut", "futurist", "symbolist"),
    criticity=Criticity("must"),
    units=(
        UnitFixture(
            id="u1",
            title="Leer el CSV",
            level="hard",
            artifacts=("parser.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from parser import leer_csv; '
                "filas = leer_csv('ciudad,ventas\\nmadrid,10\\nlugo,5\\n'); "
                "assert len(filas) == 2; assert filas[0]['ciudad'] == 'madrid'\""
            ),
        ),
        UnitFixture(
            id="u2",
            title="Sumar por columna",
            level="medium",
            artifacts=("agregado.py",),
            depends_on=("u1",),
            criterion=(
                'python3 -c "from agregado import sumar_por; '
                "filas = [{'ciudad': 'madrid', 'ventas': '10'}, "
                "{'ciudad': 'madrid', 'ventas': '7'}]; "
                "assert sumar_por(filas, 'ventas') == {'madrid': 17}\""
            ),
        ),
        UnitFixture(
            id="u3",
            title="Renderizar el agregado",
            level="soft",
            artifacts=("render.py",),
            depends_on=("u2",),
            criterion=(
                'python3 -c "from parser import leer_csv; from agregado import sumar_por; '
                "from render import render; "
                "filas = leer_csv('ciudad,ventas\\nmadrid,10\\nlugo,5\\nmadrid,7\\n'); "
                "assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; "
                "assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')\""
            ),
        ),
    ),
    interfaces=(
        InterfaceFixture(
            signature="leer_csv(texto) -> list[dict]",
            produces="u1",
            consumes="u2",
            artifact="parser.py",
        ),
        InterfaceFixture(
            signature="sumar_por(filas, columna) -> dict",
            produces="u2",
            consumes="u3",
            artifact="agregado.py",
        ),
    ),
    criteria=(
        'python3 -c "from parser import leer_csv; from agregado import sumar_por; '
        "from render import render; "
        "filas = leer_csv('ciudad,ventas\\nmadrid,10\\nlugo,5\\nmadrid,7\\n'); "
        "assert sumar_por(filas, 'ventas') == {'madrid': 17, 'lugo': 5}; "
        "assert render({'lugo': 5, 'madrid': 17}).splitlines()[0].endswith('17')\"",
    ),
)

GESTOR = TaskFixture(
    id="gestor",
    title="Gestor de tareas en memoria",
    difficulty="dificil",
    statement=(
        "Escribe un gestor de tareas en memoria, en ocho ficheros, con esta API exacta y solo con "
        "la biblioteca estándar. `modelos.py`: una entidad `Tarea(id, titulo, prioridad, estado, "
        "vencimiento)` con `prioridad` en `alta|media|baja`, `estado` en `pendiente|hecha` y "
        "`vencimiento` una fecha ISO o `None`, que valide sus invariantes al construirla. "
        "`validacion.py`: `validar(datos)` que devuelve la lista de errores de un diccionario con "
        "los campos de la tarea (lista vacía si es válido). `almacen.py`: una clase `Almacen` con "
        "`alta(tarea)`, `baja(id)` que devuelve `True` si la quitó y `False` si no estaba, "
        "`buscar(texto)` y `listar()`, siempre en orden de alta. `filtros.py`: "
        "`por_prioridad(tareas, prioridad)` y `por_estado(tareas, estado)`. `informe.py`: "
        "`resumen(tareas)` que devuelve un texto con el total, el desglose por estado y una línea "
        "de vencidas, y `vencidas(tareas, hoy)` con las no hechas cuyo vencimiento es anterior a "
        "`hoy`. `exportador.py`: `a_json(tareas)` que devuelve la lista de diccionarios en JSON y "
        "`a_csv(tareas)` con una cabecera de nombres de campo. `servicio.py`: una fachada "
        "`Servicio` con `agregar(titulo, prioridad, vencimiento=None)` que devuelve la tarea "
        "creada o `None` si no es válida, `completar(id)`, `pendientes()`, `resumen()` y "
        "`exportar(formato)`. Y `cli.py`: un `main(argv=None)` que entienda `agregar <titulo> "
        "<prioridad>`, `listar`, `completar <id>` y `resumen`, y devuelva 0."
    ),
    required_profile=_profile("planner", "creative", "symbolist"),
    criticity=Criticity("must"),
    size="grande",
    units=(
        UnitFixture(
            id="u1",
            title="La entidad Tarea",
            level="hard",
            artifacts=("modelos.py",),
            depends_on=(),
            criterion=(
                'python3 -c "from modelos import Tarea; '
                "t = Tarea(id='1', titulo='comprar pan', prioridad='alta', estado='pendiente', "
                "vencimiento=None); assert t.titulo == 'comprar pan'; assert t.vencimiento is None; "
                "assert Tarea(id='2', titulo='pagar luz', prioridad='baja', estado='hecha', "
                "vencimiento='2026-01-01').estado == 'hecha'\""
            ),
        ),
        UnitFixture(
            id="u2",
            title="Los validadores de campo",
            level="medium",
            artifacts=("validacion.py",),
            depends_on=("u1",),
            criterion=(
                'python3 -c "from validacion import validar; '
                "assert validar({'titulo': 'comprar pan', 'prioridad': 'alta', "
                "'estado': 'pendiente', 'vencimiento': None}) == []; "
                "errores = validar({'titulo': '', 'prioridad': 'urgente', "
                "'estado': 'pendiente', 'vencimiento': None}); assert len(errores) >= 2\""
            ),
        ),
        UnitFixture(
            id="u3",
            title="El almacén",
            level="hard",
            artifacts=("almacen.py",),
            depends_on=("u1", "u2"),
            criterion=(
                'python3 -c "from modelos import Tarea; from almacen import Almacen; '
                "a = Almacen(); t = Tarea(id='1', titulo='comprar pan', prioridad='alta', "
                "estado='pendiente', vencimiento=None); a.alta(t); assert a.listar() == [t]; "
                "assert a.buscar('pan') == [t]; assert a.buscar('luz') == []; "
                "assert a.baja('1') is True; assert a.baja('1') is False; "
                "assert a.listar() == []\""
            ),
        ),
        UnitFixture(
            id="u4",
            title="Los filtros",
            level="medium",
            artifacts=("filtros.py",),
            depends_on=("u3",),
            criterion=(
                'python3 -c "from modelos import Tarea; from filtros import por_prioridad, '
                "por_estado; "
                "tareas = [Tarea(id='1', titulo='a', prioridad='alta', estado='pendiente', "
                "vencimiento=None), Tarea(id='2', titulo='b', prioridad='baja', estado='hecha', "
                "vencimiento=None)]; assert por_prioridad(tareas, 'alta') == [tareas[0]]; "
                "assert por_estado(tareas, 'hecha') == [tareas[1]]; "
                "assert por_prioridad(tareas, 'media') == []\""
            ),
        ),
        UnitFixture(
            id="u5",
            title="El informe",
            level="soft",
            artifacts=("informe.py",),
            depends_on=("u3",),
            criterion=(
                'python3 -c "from modelos import Tarea; from informe import resumen, vencidas; '
                "tareas = [Tarea(id='1', titulo='a', prioridad='alta', estado='pendiente', "
                "vencimiento='2020-01-01'), Tarea(id='2', titulo='b', prioridad='baja', "
                "estado='hecha', vencimiento=None)]; texto = resumen(tareas); "
                "assert '2' in texto and 'vencidas' in texto.lower(); "
                "assert vencidas(tareas, '2026-01-01') == [tareas[0]]; "
                "assert vencidas(tareas, '2019-01-01') == []\""
            ),
        ),
        UnitFixture(
            id="u6",
            title="El exportador",
            level="soft",
            artifacts=("exportador.py",),
            depends_on=("u3",),
            criterion=(
                'python3 -c "import json; from modelos import Tarea; from exportador import '
                "a_json, a_csv; "
                "tareas = [Tarea(id='1', titulo='a', prioridad='alta', estado='pendiente', "
                "vencimiento=None)]; assert json.loads(a_json(tareas))[0]['id'] == '1'; "
                "assert a_csv(tareas).splitlines()[0].startswith('id')\""
            ),
        ),
        UnitFixture(
            id="u7",
            title="La fachada que lo une",
            level="hard",
            artifacts=("servicio.py",),
            depends_on=("u4", "u5", "u6"),
            criterion=(
                'python3 -c "from servicio import Servicio; s = Servicio(); '
                "t = s.agregar('comprar pan', 'alta'); assert t is not None; "
                "assert s.pendientes() == [t]; assert s.completar(t.id) is True; "
                "assert s.pendientes() == []; assert s.agregar('', 'alta') is None; "
                "assert s.exportar('json').startswith('[')\""
            ),
        ),
        UnitFixture(
            id="u8",
            title="La línea de comandos",
            level="medium",
            artifacts=("cli.py",),
            depends_on=("u7",),
            criterion=(
                'python3 -c "from cli import main; '
                "assert main(['agregar', 'comprar pan', 'alta']) == 0; "
                "assert main(['listar']) == 0\""
            ),
        ),
    ),
    interfaces=(
        InterfaceFixture(
            signature=(
                "Tarea(id, titulo, prioridad en alta|media|baja, estado en pendiente|hecha, "
                "vencimiento ISO o None)"
            ),
            produces="u1",
            consumes="u2",
            artifact="modelos.py",
        ),
        InterfaceFixture(
            signature=(
                "Tarea(id, titulo, prioridad en alta|media|baja, estado en pendiente|hecha, "
                "vencimiento ISO o None)"
            ),
            produces="u1",
            consumes="u3",
            artifact="modelos.py",
        ),
        InterfaceFixture(
            signature="validar(datos) -> list[str], vacía si los campos son válidos",
            produces="u2",
            consumes="u3",
            artifact="validacion.py",
        ),
        InterfaceFixture(
            signature=(
                "Almacen.alta(tarea), baja(id) -> bool, buscar(texto) -> list[Tarea], "
                "listar() -> list[Tarea] en orden de alta"
            ),
            produces="u3",
            consumes="u4",
            artifact="almacen.py",
        ),
        InterfaceFixture(
            signature="Almacen.listar() -> list[Tarea] en orden de alta",
            produces="u3",
            consumes="u5",
            artifact="almacen.py",
        ),
        InterfaceFixture(
            signature="Almacen.listar() -> list[Tarea] en orden de alta",
            produces="u3",
            consumes="u6",
            artifact="almacen.py",
        ),
        InterfaceFixture(
            signature=(
                "Almacen.alta(tarea), baja(id) -> bool, buscar(texto) -> list[Tarea], "
                "listar() -> list[Tarea] en orden de alta"
            ),
            produces="u3",
            consumes="u7",
            artifact="almacen.py",
        ),
        InterfaceFixture(
            signature=(
                "por_prioridad(tareas, prioridad) -> list[Tarea], "
                "por_estado(tareas, estado) -> list[Tarea]"
            ),
            produces="u4",
            consumes="u7",
            artifact="filtros.py",
        ),
        InterfaceFixture(
            signature=(
                "resumen(tareas) -> str con el total, el desglose por estado y las vencidas; "
                "vencidas(tareas, hoy) -> list[Tarea] no hechas con vencimiento anterior a hoy"
            ),
            produces="u5",
            consumes="u7",
            artifact="informe.py",
        ),
        InterfaceFixture(
            signature=(
                "a_json(tareas) -> str, la lista de diccionarios en JSON; "
                "a_csv(tareas) -> str con cabecera de nombres de campo"
            ),
            produces="u6",
            consumes="u7",
            artifact="exportador.py",
        ),
        InterfaceFixture(
            signature=(
                "Servicio.agregar(titulo, prioridad, vencimiento=None) -> Tarea o None, "
                "completar(id) -> bool, pendientes() -> list[Tarea], resumen() -> str, "
                "exportar(formato) -> str"
            ),
            produces="u7",
            consumes="u8",
            artifact="servicio.py",
        ),
    ),
    criteria=(
        'python3 -c "import json; from servicio import Servicio; from filtros import '
        "por_prioridad; from exportador import a_json; "
        "s = Servicio(); a = s.agregar('comprar pan', 'alta', '2020-01-01'); "
        "b = s.agregar('pagar luz', 'baja'); assert a is not None and b is not None; "
        "assert len(s.pendientes()) == 2; "
        "assert por_prioridad(s.pendientes(), 'alta') == [a]; "
        "assert json.loads(a_json(s.pendientes()))[0]['titulo'] == 'comprar pan'; "
        "assert s.completar(a.id) is True; assert len(s.pendientes()) == 1; "
        "assert 'vencidas' in s.resumen().lower()\"",
    ),
)

TASKS: tuple[TaskFixture, ...] = (SUMA, CALCULADORA, IBAN, NOTAS, LOGIN, CSV, GESTOR)


def find_tasks(ids: Sequence[str]) -> tuple[TaskFixture, ...]:
    """Devuelve las tareas pedidas y lanza UnknownTaskError si alguna no existe."""
    known = {task.id: task for task in TASKS}
    unknown = [task_id for task_id in ids if task_id not in known]
    if unknown:
        raise UnknownTaskError(unknown, tuple(known))
    return tuple(known[task_id] for task_id in ids)
