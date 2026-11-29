# app/face_auth/reasons.py
# ------------------------------------------------------------
# The face check explains every result with a short Russian text ("reason", kept as it was for
# programs and old pages). The web pages speak 4 languages, so every answer ALSO gets
#   reason_code    a stable code, e.g. "no_turn_right"          (None = unknown text)
#   reason_params  the numbers inside the text, e.g. {"turn": "0.05", "min": "0.2"}
# The page shows t("facereason." + reason_code, reason_params) (locales/*.json), else the Russian text.
# The codes come from the texts themselves (one table below), so service.py / liveness.py / engine.py
# stay unchanged. tests/test_face_reasons.py checks that every text of those files has a code.
# ------------------------------------------------------------
import re

DIRECTION = {"вправо": "right", "влево": "left"}

# (regular expression for the Russian text, code, names of the numbers in it)
PATTERNS = [
    (r"лицо не найдено\. Сядьте лицом к камере, при хорошем свете", "no_face_enroll", ()),
    (r"лицо не найдено \(.*\)", "no_face", ()),
    (r"в кадре (\d+) лица \(.*\) - в кадре должен быть один человек", "many_faces", ("n",)),
    (r"в кадрах «смотрите прямо» разные лица", "different_fronts", ()),
    (r"биометрия пройдена: лицо и повороты головы сохранены", "enrolled", ()),
    (r"это другой человек \(сходство ниже порога\)", "other_person", ()),
    (r"тот же человек", "same_person", ()),
    (r"живой человек: оба поворота головы подтверждены", "live_ok", ()),
    (r"неизвестное направление", "bad_direction", ()),
    (r"мало кадров с лицом \((\d+) из нужных (\d+)\)\. Держите лицо в кадре", "few_frames", ("got", "need")),
    (r"в одном из кадров другой человек или лицо не похоже \(сходство (-?[\d.]+) < ([\d.]+)\)",
     "swapped_face", ("score", "min")),
    (r"голова повернулась не в ту сторону\. Нужно повернуть (вправо|влево)", "wrong_way_{dir}", ()),
    (r"поворот (вправо|влево) не обнаружен \(сдвиг (-?[\d.]+), нужно не меньше ([\d.]+)\)\. Поверните голову сильнее",
     "no_turn_{dir}", ("turn", "min")),
    (r"поворот (вправо|влево) есть", "turn_ok_{dir}", ()),
    (r"смотрите прямо в камеру и начните проверку заново", "not_frontal", ()),
    (r"картинку не удалось прочитать \(нужен JPG или PNG\)", "bad_image", ()),
    (r"картинка слишком маленькая", "small_image", ()),
    (r"файл с фото не найден", "no_file", ()),
    (r"Подтвердить личность по лицу не получится: для этих данных нет биометрии\..*", "no_biometrics", ()),
]
COMPILED = [(re.compile(rx + r"\Z", re.S), code, names) for rx, code, names in PATTERNS]
CODES = sorted({code.replace("{dir}", d) for _, code, _ in PATTERNS for d in ("right", "left")})


def describe(reason):
    """Russian reason text -> (code, params). Unknown text -> (None, {})."""
    text = str(reason or "").strip()
    for pattern, code, names in COMPILED:
        found = pattern.match(text)
        if not found:
            continue
        groups = list(found.groups())
        if "{dir}" in code:
            code = code.replace("{dir}", DIRECTION[groups.pop(0)])
        return code, dict(zip(names, groups))
    return None, {}


def annotate(result):
    """Add reason_code / reason_params to an answer of the face check (and to each of its steps)."""
    if isinstance(result, dict):
        if "reason" in result:
            result["reason_code"], result["reason_params"] = describe(result["reason"])
        for step in result.get("steps") or []:
            if isinstance(step, dict) and "reason" in step:
                step["reason_code"], step["reason_params"] = describe(step["reason"])
    return result
