"""Lo que dice la mascota según lo que está pasando.

Hay dos fuentes: frases preparadas, que salen al instante y llevan los datos reales, y frases que
escribe el modelo del chat. A estas últimas no se les permiten números: los inventaría.
"""

import random
import re

from .alerts import GIB, Growth
from .mood import Hog, Mood
from .projects import Commit
from .sensors import DriveSpace, OllamaModel, Snapshot

# El modelo solo opina en estados tranquilos: con calor o sin contexto, sería sumarle trabajo.
CALM = (Mood.NORMAL, Mood.NORMAL_MUSIC, Mood.OUT_OF_BREATH)
MAX_LENGTH = 100
TOPIC_LENGTH = 36

_GREETING = re.compile(r"^(hola|buenas|buen d[ií]a|che|hey|hi|hello)\b[\s,.!:]*", re.IGNORECASE)
_HOT = (Mood.HOT, Mood.HOT_CRITICAL)
_ANNOYED = (Mood.ANNOYED, Mood.ANNOYED_CRITICAL)


def topic(question: str) -> str:
    """Las primeras palabras de un texto, para citarlo."""
    line = next((line for line in question.splitlines() if line.strip()), "")
    text = " ".join(line.split())
    text = (_GREETING.sub("", text) or text).strip(" ¿?¡!.,:;\"'«»")
    if len(text) <= TOPIC_LENGTH:
        return text
    cut = text[:TOPIC_LENGTH]
    if " " in cut and text[TOPIC_LENGTH] != " ":
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,.:;") + "..."


def achievement(commit: Commit) -> str:
    about, project = topic(commit.message), topic(commit.project)
    return f"Commit en {project}: «{about}»" if about else f"Commit en {project}"


def hog(hog: Hog) -> str:
    using = "ocupando" if hog.resource == "RAM" else "usando"
    advice = random.choice(("Yo lo apagaría.", "Yo lo cerraría.", "¿Y si lo cerramos?"))
    return f"{hog.name} está {using} el {hog.pct:.0f} % de la {hog.resource}. {advice}"


def boosted(s: Snapshot | None) -> str:
    return f"¡Dale, {_model(s)}! Te dejo pasar primero por 10 minutos."


NOT_BOOSTED = "Windows no me dejó darle prioridad al modelo."


def split_model(model: OllamaModel, pct: float) -> str:
    name = _short(model.name)
    if not model.size_vram:
        return f"{name} quedó entero en la RAM, sin usar la GPU. Por eso va lento."
    return f"El {pct:.0f} % de {name} no entró en la GPU. Por eso va más lento."


def low_disk(drive: DriveSpace) -> str:
    left = f"{drive.free / GIB:.0f} GB en {drive.name}"
    return f"Quedan {left}. ¿Hay algún modelo que ya no uses?"


def growth(growth: Growth) -> str:
    before, after = (f"{gib:.1f}".replace(".", ",") for gib in (growth.before, growth.after))
    span = "una hora" if growth.minutes == 60 else f"{growth.minutes} minutos"
    return f"{growth.name} pasó de {before} a {after} GB en {span}. ¿Y si lo reiniciás?"


def prepared(
    mood: Mood, reason: str, previous: Mood, snapshot: Snapshot | None, question: str = ""
) -> str | None:
    """`question`: la del chat propio, si viene al caso. None: que use la frase de la mascota."""
    options = _options(mood, reason, previous, snapshot, topic(question))
    return random.choice(options) if options else None


def _options(
    mood: Mood, reason: str, previous: Mood, s: Snapshot | None, about: str
) -> tuple[str, ...]:
    model = _model(s)
    match mood:
        case Mood.THINKING if about:
            return (f"«{about}»... a ver, a ver.", f"Mmm, «{about}». Dejame pensar.")
        case Mood.THINKING if model:
            used = s.runner.context_used
            if used:
                return (f"{model} está en eso. Van {used} tokens de contexto.",)
            return (f"{model} se puso a trabajar.", f"Le toca pensar a {model}.")
        case Mood.OUT_OF_BREATH if about:
            return (f"Me cortaron en plena respuesta sobre «{about}».",)
        case Mood.CONTENT:
            if not model:
                return ("Prrr... Con Ollama en pausa, soy todo tuyo.",)
            if s.runner.generating:
                return (f"Prrr... Shh, que {model} está escribiendo.",)
            return (f"Prrr... {model} está libre, preguntame algo.",)
        case Mood.NORMAL | Mood.NORMAL_MUSIC if previous is Mood.THINKING:
            if about:
                return (f"Listo lo de «{about}».", f"Ahí tenés: «{about}».")
            return ("Listo, terminó de responder.",)
        case Mood.NORMAL | Mood.NORMAL_MUSIC if previous in _HOT:
            return ("Uf, ya refrescó. Mucho mejor.",)
        case Mood.NORMAL | Mood.NORMAL_MUSIC if previous is Mood.OVERWHELMED:
            return ("Ya hay menos trabajo. Respiro.",)
        case Mood.NORMAL | Mood.NORMAL_MUSIC if previous in _ANNOYED:
            return ("Tengo lugar de nuevo en la memoria.",)
    if not reason:
        return ()
    match mood:
        case Mood.NORMAL_MUSIC:
            return ("¡Temazo! Subile.", "Esta me gusta.", "Dale, que la bailo.")
        case Mood.OFFLINE:
            return (
                "Mejor offline, ¿eh?",
                "Sin internet. Mejor así, ¿eh?",
                "Se cortó internet. Yo ni me enteré.",
            )
        case Mood.CONTENT_CRITICAL:
            return (f"¡{reason}! ¡Eso es!", f"¡{reason}! ¡Qué nivel!", f"¡{reason}! ¡A festejar!")
        case Mood.HOT:
            return (f"{reason}. ¿Abrimos una ventana?", f"{reason}. Estoy sudando.")
        case Mood.HOT_CRITICAL:
            return (f"¡{reason}! ¡Bajale un cambio!", f"¡{reason}! ¡Me derrito!")
        case Mood.OVERWHELMED:
            return (f"{reason}. ¿Cerramos algo?", f"{reason}. ¡No doy abasto!")
        case Mood.ANNOYED | Mood.ANNOYED_CRITICAL:
            total, used = s.runner.context_total, s.runner.context_used
            left = f"Me quedan {max(0, total - used)} tokens." if total and used else ""
            if mood is Mood.ANNOYED:
                return (f"{reason}. {left}".strip(),)
            return (f"¡{reason}! {left} Empezá otra conversación.".replace("  ", " "),)
        case Mood.ASLEEP:
            return (f"{reason}. Aprovecho para la siesta.", f"{reason}. Zzz...")
    return ()


def _model(s: Snapshot | None) -> str:
    """El modelo cargado, si no hay dudas de cuál es."""
    if s is None or len(s.ollama.models) != 1:
        return ""
    return _short(s.ollama.models[0].name)


def _short(model: str) -> str:
    name = model.rsplit("/", 1)[-1].removesuffix(":latest")
    return name if len(name) <= 28 else name[:27] + "…"


# --- Frases del modelo ---

FINISHED = "que comente con gracia el tema del que acaban de hablar"
CUT = "que se queje de que cortaron la respuesta a la mitad"
PETTED = "de alegría porque te acariciaron, relacionada con el tema de la charla"


def request(situation: str, personality: str) -> str:
    who = " ".join(personality.split()) or "un gato simpático"
    return (
        f"Pausa en la charla. Ahora hacé de mascota de escritorio del usuario: {who}. "
        f"Decí una sola frase, de menos de 12 palabras, {situation}. "
        "Respondé únicamente la frase, en el idioma de la charla, "
        "sin comillas, sin emojis y sin números."
    )


def clean(text: str) -> str | None:
    """La frase lista para mostrar, o None si el modelo no hizo caso."""
    text = re.sub(r"<think>.*?(</think>|$)", "", text, flags=re.DOTALL)
    line = next((line for line in text.splitlines() if line.strip()), "")
    line = "".join(char for char in line if char.isprintable())
    line = " ".join(line.split()).strip("\"'«»“”*_` ")
    if not re.search(r"[^\W\d_]", line) or len(line) > MAX_LENGTH or re.search(r"\d", line):
        return None
    return line
