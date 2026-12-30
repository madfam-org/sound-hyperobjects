"""Bilingual listening instructions and per-cartridge credit ledger."""

from __future__ import annotations

from collections import Counter
from html import escape

from .catalogue import SOLVERS, peer
from .voicing import PAIRED_EFFORT

HINTS = {
    "strings": (
        "Follow the vibrating span to its supports. Move the contact towards the bridge and listen to the change in the high partials.",
        "Sigue el tramo vibrante hasta sus apoyos. Acerca el punto de contacto al puente y escucha cómo cambian los parciales agudos.",
    ),
    "winds": (
        "Compare the pressure at the inlet with the pressure further down the bore. Look for a node that moves when you change the fingering or register.",
        "Compara la presión de entrada con la del interior del tubo. Busca un nodo que cambie de posición al cambiar la digitación o el registro.",
    ),
    "pipes": (
        "Compare the strongest component of two air columns. Inspect their lengths and end conditions.",
        "Compara el componente más intenso de dos columnas de aire. Observa sus longitudes y las condiciones en sus extremos.",
    ),
    "bars": (
        "Compare the bar and its resonator. Try a strike near a support, then move it towards the centre. Different modes survive the change of contact.",
        "Compara la barra y el resonador. Golpea cerca de un apoyo y después más cerca del centro. Observa qué modos permanecen al mover el punto de contacto.",
    ),
    "drums": (
        "Move between the centre and the rim. A mode with little displacement at the contact receives less energy.",
        "Compara el centro con el borde. Un modo con poco desplazamiento en el punto de contacto recibe menos energía.",
    ),
    "reeds": (
        "Listen to the onset before the tongue settles into periodic motion. Compare the tip with the clamped end.",
        "Escucha el ataque antes de que la lengüeta alcance el movimiento periódico. Compara la punta con el extremo fijo.",
    ),
    "metals": (
        "Move the point of impact along the profile. Compare the partials that survive the first impact with the ones that quickly fade.",
        "Cambia el punto de impacto a lo largo del perfil. Compara los parciales que permanecen tras el ataque con los que se apagan pronto.",
    ),
    "mouth": (
        "Vary the oral resonance while keeping the same elastic tongue. Listen for a different harmonic coming forward.",
        "Cambia la resonancia de la boca sin cambiar la lengüeta elástica. Escucha cómo se destaca un armónico distinto.",
    ),
    "electronics": (
        "Compare the two oscillator paths and inspect one period of the electrical signal before interpreting the acoustic waveform.",
        "Compara las dos rutas de los osciladores y examina un periodo de la señal eléctrica antes de interpretar la onda acústica.",
    ),
    "theremin": (
        "Compare two nearby hand positions. Read the oscillator difference and the local frequency gradient in hertz per millimetre.",
        "Compara dos posiciones cercanas de la mano. Revisa la diferencia entre osciladores y el gradiente local de frecuencia en hercios por milímetro.",
    ),
    "ocarina": (
        "Change the open holes and inspect the air volume and the conductance of the openings. The model uses a common pressure inside the vessel.",
        "Cambia los orificios abiertos y observa el volumen de aire y la conductancia de las aberturas. El modelo usa una presión común dentro de la cavidad.",
    ),
    "classical-guitar": (
        "Compare an open string with the same note stopped on a lower string. Trace the bridge load into the braced soundboard. Inspect the sign of the displacement on either side of the sound hole.",
        "Compara una cuerda al aire con la misma nota pisada en una cuerda más grave. Sigue la carga del puente hasta la tapa con su varetaje. Observa el signo del desplazamiento a ambos lados de la boca.",
    ),
    "piano": (
        "Compare a single bass wire with a treble unison. The hammer contacts the course once. Individual wires can beat against one another.",
        "Compara una cuerda grave con un grupo de cuerdas agudas al unísono. El martillo golpea el grupo una vez y las cuerdas pueden producir batimientos.",
    ),
    "cimbalom": (
        "Compare the two sides of a divided course. The bridge changes the vibrating length while the two segments share a tension.",
        "Compara los dos lados de un orden dividido. El puente cambia la longitud vibrante y los dos tramos comparten una tensión.",
    ),
    "tabla": (
        "Compare a strike near the black loading with a strike in the clear ring. Try a paired stroke. The displaced bass loading breaks circular symmetry.",
        "Compara un golpe cerca de la carga negra con otro en el anillo libre. Prueba un golpe doble. La carga descentrada del tambor grave rompe la simetría circular.",
    ),
    "drum-kit": (
        "Compare the two hi-hat plates with the pedal held and released. Then inspect the additional wires activated by the snare head.",
        "Compara los dos platillos del contratiempo con el pedal pisado y suelto. Luego observa los bordones que activa el parche de la tarola.",
    ),
    "bowed": (
        "Compare bowing with a pluck on the same string. Trace the lateral motion of the bridge into the vibrating table.",
        "Compara el arco con el pizzicato en la misma cuerda. Sigue el movimiento lateral del puente hasta la tapa vibrante.",
    ),
    "electric": (
        "Compare pickup positions. Each blade averages the moving string across its own width. A node above a pickup weakens that harmonic.",
        "Compara posiciones de pastilla. Cada pieza polar promedia el movimiento de la cuerda sobre su propio ancho. Un nodo sobre la pastilla atenúa ese armónico.",
    ),
    "hurdy-gurdy": (
        "Compare a drone with a stopped chanter. The rim stays in the same place while the tangent changes the speaking length.",
        "Compara un bordón con una cuerda melódica pisada. El borde de la rueda conserva su posición mientras la tangente cambia la longitud vibrante.",
    ),
    "didgeridoo": (
        "Compare the lip-driven registers of the same tube. Inspect the pressure along the changing bore at each operating point.",
        "Compara los registros que producen los labios en el mismo tubo. Examina la presión a lo largo de la perforación variable en cada registro.",
    ),
    "tambourine": (
        "Compare a strike and a shake. Follow the difference between head motion and the delayed contact of the metal jingles.",
        "Compara un golpe con una sacudida. Observa la diferencia entre el parche y el contacto retardado de las sonajas metálicas.",
    ),
}

RELATION = {
    "direct": (
        "Calibration uses CC0 observations of this instrument type.",
        "La calibración usa observaciones CC0 de este tipo de instrumento.",
    ),
    "components": (
        "Calibration uses CC0 observations of separate kit components.",
        "La calibración usa observaciones CC0 de piezas individuales de la batería.",
    ),
    "related": (
        "The CC0 calibration comes from a ganjo, a related instrument.",
        "La calibración CC0 procede de un ganjo, instrumento emparentado con el banjo.",
    ),
    "model": (
        "The acoustic parameters are model estimates. There is no recording calibration.",
        "Los parámetros acústicos son estimaciones del modelo. No hay calibración con grabaciones.",
    ),
}


def credit_table(ids, records):
    sources = {r["id"]: r for r in records}
    rows = []
    for uid in ids:
        row = sources[uid]
        if row["licence"] != "CC0-1.0" or row["split"] != "fit" or row["exclude"]:
            raise ValueError("Ineligible source")
        creator = escape(row["creator"]).replace("|", "&#124;")
        rows.append(f"| [{creator}](<{row['url']}>) | `{row['library']}` | `{uid}` |")
    return "\n".join(
        [
            "## Sources · Fuentes",
            "",
            (
                "Each ID identifies the immutable revision, member and SHA-256 in the [source ledger](../../docs/instruments/references/sources.jsonl.gz). "
                "Only relative level, band and harmonic statistics enter the fit. "
                "See [licence evidence](../../docs/instruments/references/libraries.json), [CC0](../../docs/licences/CC0-1.0.txt) and [dataset credits](../../NOTICE.md)."
            ),
            "",
            "Cada ID identifica la revisión, el archivo y su SHA-256 en el registro. La calibración conserva estadísticas de nivel relativo, bandas y armónicos. Las grabaciones permanecen fuera de este proyecto.",
            "",
            "| Creator · Autor | Collection · Colección | ID |",
            "|---|---|---|",
            *rows,
        ]
    )


def notes(name, net, port, ref, records):
    origin = net["origin"]
    slug = origin["slug"]
    hint = HINTS.get(slug, HINTS.get(net["family"], HINTS[SOLVERS[slug]]))
    trial = net["ports"][port]
    other, en, es = peer(net)
    response = net["response"]
    rel = RELATION[response.get("relation", "model")]
    ids = response.get("ids", [])
    source = f"{origin['repository']}/tree/{origin['commit']}/assemblies/{slug}"
    paths = sum(len(s["modes"]) for s in net["systems"])
    systems = len(net["systems"])
    locations = len(net["ports"])
    emitted = len(net["radiation"])
    counts = Counter(s["law"] for s in net["systems"])
    laws = ", ".join(f"`{k}` × {v}" for k, v in sorted(counts.items()))
    body = [
        f"# {name['en']} · {name['es']}",
        "",
        (
            f"Select **{trial['label']['en']}** (port {port}, counting from zero). {hint[0]} "
            f"The frequency probe starts at {ref} Hz. Compare it with [{en}](../../{other}/docs/README.md)."
        ),
        "",
        (
            f"Elige **{trial['label']['es']}** (posición {port}, desde cero). {hint[1]} "
            f"La sonda de frecuencia empieza en {ref} Hz. Compara con [{es}](../../{other}/docs/README.md)."
        ),
        "",
        (
            f"This is an unmeasured design. {rel[0]} The model predicts relative motion and sound. "
            "No recording is needed for playback."
        ),
        "",
        (
            f"Este diseño no se ha medido. {rel[1]} El modelo predice movimiento y sonido relativos. "
            "La reproducción no requiere grabaciones."
        ),
        "",
        "| Quantity · Magnitud | Value · Valor |",
        "|---|---|",
        f"| Gestures · Gestos | {locations} |",
        f"| Configurations · Configuraciones | {systems} |",
        f"| Laws · Leyes | {laws} |",
        f"| Stored element modes · Modos de los elementos | {paths if paths else 'Solved per span · Cálculo por tramo'} |",
        f"| Shared modes · Modos compartidos | {emitted} |",
        f"| Calibration records · Fuentes de calibración | {len(ids)} |",
        "",
        f"[Assembly · Ensamble]({source}) · [Graph · Grafo](../sound.graph.json) · [Manifest · Ficha](../project.json) · [Playback · Reproducción](../../docs/instruments/README.md)",
        "",
        (
            f"[MIT](../../LICENSE) covers the graph. The assembly retains its licence. "
            f"La licencia MIT cubre el grafo. El ensamble conserva su licencia ({', '.join(origin['licences'])})."
        ),
    ]
    if slug in PAIRED_EFFORT and ids:
        main = next(g for g in response["gestures"] if g["name"] == "main")
        low, high = main["touch"]
        body.extend(
            [
                "",
                "## Playing strength · Intensidad",
                "",
                (
                    f"Set `velocity` to `{low}` and then `{high}` at the same position. "
                    "The graph interpolates between the two observed effort levels. "
                    "Each estimate pools nearby pitches and efforts. The settings are relative."
                ),
                "",
                (
                    f"Prueba `velocity` en `{low}` y después en `{high}` en la misma posición. "
                    "El grafo interpola entre dos intensidades relativas. Para estimar cada "
                    "respuesta se combinan alturas e intensidades cercanas."
                ),
            ]
        )
        if slug == "electric-guitar":
            body.extend(
                [
                    "",
                    (
                        'Use `technique: "main"` for the direct pickup and `technique: "clean"` '
                        "for the clean amplifier response. The graph estimates the effect on "
                        "the sound from paired recordings. It does not simulate a specific circuit."
                    ),
                    "",
                    (
                        'Usa `technique: "main"` para la señal directa de la pastilla y '
                        '`technique: "clean"` para la respuesta del amplificador en limpio. '
                        "El grafo estima el efecto a partir de grabaciones emparejadas. "
                        "No simula un circuito específico."
                    ),
                ]
            )
        body.extend(
            [
                "",
                "[Omitted pitches and limitations · Pruebas y límites](../../docs/instruments/bench/transfer/effort/README.md)",
            ]
        )
    if ids:
        body.extend(["", credit_table(ids, records)])
    return "\n".join(body) + "\n"
