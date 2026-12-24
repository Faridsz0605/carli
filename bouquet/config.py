"""Parametros del proyecto: paleta, armado, camara, luz y palabras."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

SEMILLA = 11

# --- Paletas de rosa: (borde, base, medio, centro) ---------------------------
# REVIEW: tono final de las rosas. Cambiar ROSADO o ajustar los RGB.
ROSADOS = {
    "A": ((255, 240, 233), (255, 214, 200), (246, 178, 161), (222, 134, 118)),
    "B": ((255, 233, 223), (255, 201, 185), (239, 160, 143), (208, 112, 99)),
    "C": ((255, 230, 226), (255, 188, 180), (240, 142, 140), (205, 92, 98)),
    "D": ((255, 224, 214), (255, 178, 158), (242, 130, 112), (204, 80, 70)),
}
ROSADO = "D"


@dataclass(frozen=True)
class Colores:
    lirio: tuple = (250, 248, 243)
    lirio_sombra: tuple = (206, 210, 204)
    lirio_garganta: tuple = (196, 214, 120)
    # Tulipan: paleta de la pagina de referencia.
    tulipan: tuple = (246, 112, 146)
    tulipan_hondo: tuple = (206, 30, 86)
    tulipan_filo: tuple = (255, 230, 226)
    tulipan_base: tuple = (244, 226, 170)
    antera: tuple = (186, 96, 36)
    filamento: tuple = (214, 226, 168)
    boton: tuple = (232, 236, 206)
    boton_verde: tuple = (150, 178, 104)
    tallo: tuple = (98, 138, 66)
    hoja_clara: tuple = (112, 152, 78)
    hoja_oscura: tuple = (28, 62, 34)
    cinta_clara: tuple = (255, 226, 214)
    cinta_oscura: tuple = (186, 122, 112)


@dataclass(frozen=True)
class Camara:
    distancia: float = 17.0
    ancho_visible: float = 5.5
    alto_visible: float = 6.7
    centro_y: float = -0.62
    inclinacion: float = 16.0  # grados


@dataclass(frozen=True)
class Luz:
    direccion: tuple = (-0.55, 0.62, 0.56)
    brillo: float = 1.12
    oclusion: float = 0.58
    contorno: float = 0.50
    translucidez: float = 0.30
    relleno_celda: float = 0.56  # color de fondo de celda respecto a la letra


@dataclass(frozen=True)
class Config:
    rosado: str = ROSADO
    colores: Colores = field(default_factory=Colores)
    camara: Camara = field(default_factory=Camara)
    luz: Luz = field(default_factory=Luz)


# --- Materiales y palabras ---------------------------------------------------
VACIO, ROSA, LIRIO, TULIPAN, ESTAMBRE, TALLO, HOJA, CINTA, PETALO = range(9)

# REVIEW: palabras que forman cada parte del bouquet. Se escriben tal cual.
PALABRAS = {
    ROSA: ("Carla", "amor", "nosotros"),
    LIRIO: ("paz", "un pájaro", "confianza"),
    TULIPAN: ("admiración", "dedicación", "Carla"),
    ESTAMBRE: ("velitas",),
    TALLO: ("entrelazar",),
    HOJA: ("dormitar",),
    CINTA: ("farid", "Carla", "nosotros"),
    PETALO: ("Carla", "amor"),
}
SEPARADOR = "."
LUZ_MINIMA = 5  # por debajo no se escribe letra


@dataclass(frozen=True)
class Guion:
    """Tiempos del video en segundos y frase final."""

    # REVIEW: frase de cierre, una linea por elemento.
    frase: tuple = ("te amo", "mi amor,", "mi Carla", "con c")
    negro_inicial: float = 1.0
    construir: float = 15.0
    contemplar: float = 27.0
    deconstruir: float = 9.0
    reunir: float = 6.5   # las letras viajan hasta formar la frase
    leer: float = 8.0
    apagar: float = 3.0
    vuelta: float = 30.0  # segundos por giro completo, derecha a izquierda

    @property
    def duracion(self) -> float:
        return (self.negro_inicial + self.construir + self.contemplar + self.deconstruir
                + self.reunir + self.leer + self.apagar)


# REVIEW: ritmo del video. Construye mas lento para que el codigo se alcance a seguir.
GUION_VIDEO = replace(Guion(), negro_inicial=2.5, construir=40.0)


@dataclass(frozen=True)
class Petalos:
    """Petalos que caen detras del bouquet."""

    cantidad: int = 44
    luz: float = 0.42        # respecto a las flores: fondo, no protagonista
    luz_frase: float = 0.16  # durante la frase final
    caida: tuple = (0.22, 0.46)  # unidades por segundo
    tamano: tuple = (0.13, 0.27)
    fondo: tuple = (-3.6, -1.9)  # profundidad: siempre detras de las flores
