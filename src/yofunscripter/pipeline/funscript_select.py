"""Sidecar'ы папки источников -> порядок склейки по плотности тиков и отбор по порогу.

    python scripts/funscript_select.py                              # configs: source_dir
    python scripts/funscript_select.py --source video_source --min-waves 3 --max-waves 0

Выход: runs/funscript/selection.csv — отобранные клипы с `order` 1..N (`tick_rate`
возрастает) и отброшенные с причиной. Файл фиксирует порядок, чтобы повторный прогон
дал ту же последовательность.

Мера порядка — `tick_rate` = тиков в секунду (все тики: экстремумы + фаза + якоря),
то есть то, что реально ощущается на устройстве. Раньше сортировка была по `wave_rate`
(волны в секунду), и клипы с рваным треком вставали в начало: `seg-0144` 0.8 волн/с
(6 принятых экстремумов), но сетка фазы по медиане 120 мс даёт 7.96 тиков/с — плотность
как у самого быстрого клипа склейки, и график в начале круче, чем в середине. `wave_rate`
остаётся в сайдкаре и в проверке (он = волны / длительность); режим `waves_asc` считает
ту же меру по сцене целиком, а порядок по ЧИСЛУ волн (как было раньше) вставлял
бешеный короткий клип в середину спокойных — см. `order_kept`.

Отбор и сортировка поштучные: пороги `min_waves` / `max_waves` (0 = верхнего порога нет),
`min_wave_rate` (волн в секунду, 0 = порога нет) и проверка на пустой sidecar смотрят на
каждый клип отдельно — нарезанный клип это отдельная сцена склейки, и куски одного
исходного плана (`_000`, `_001`) между собой не связаны.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

from .funscript_common import ROOT, load_config, read_rows, write_rows, video_duration_ms

SELECTION_COLUMNS = ("order", "name", "clip", "sidecar", "waves", "wave_rate",
                     "tick_rate", "duration_ms", "ticks", "status", "reason")

SORT_TICK_RATE = "tick_rate"
SORT_WAVES_ASC = "waves_asc"
SORT_WAVES_DESC = "waves_desc"
SORT_KEEP = "keep"
SORT_RANDOM = "random"
SORT_MODES = (SORT_TICK_RATE, SORT_WAVES_ASC, SORT_WAVES_DESC, SORT_KEEP, SORT_RANDOM)
#: The key of the catalog for each mode: the window shows the label, the console of the
#: merge names the order in the language of the window. One source for both.
SORT_LABEL_KEYS = {
    SORT_TICK_RATE: "sort_tick_rate",
    SORT_WAVES_ASC: "sort_waves_asc",
    SORT_WAVES_DESC: "sort_waves_desc",
    SORT_KEEP: "sort_keep",
    SORT_RANDOM: "sort_random",
}

#: Режим -> (столбец, знак): порядок по ПЛОТНОСТИ клипа (столбец / длительность).
#: По числу волн порядок был до этой правки: 10-секундный клип с 8 волнами (0.8 волн/с,
#: спокойный) и 3-секундный клип с 8 волнами (2.7 волн/с, бешеный) дают один ключ, и
#: такой клип вставал в середину спокойных; равные ключи разрешались по имени, то есть
#: блок с равным числом волн шёл по именам файлов.
DENSITY = {SORT_TICK_RATE: ("ticks", 1), SORT_WAVES_ASC: ("waves", 1), SORT_WAVES_DESC: ("waves", -1)}


def order_kept(kept: list[dict], sort_mode: str) -> None:
    """Порядок отобранных клипов по `sort_mode` (ряд перезаписывается на месте).

    Каждый клип сортируется сам по себе: `tick_rate` = тиков в секунду (все тики),
    `waves_asc` / `waves_desc` = волн в секунду, `keep` = порядок имён, `random` =
    перемешивание, посев = имена клипов, поэтому повторный прогон той же папки даёт ту
    же последовательность (selection.csv фиксирует порядок). Куски одного исходного плана
    (`_000`, `_001`) в склейке независимы и стоят там, где их плотность.
    """
    if sort_mode not in SORT_MODES:
        raise ValueError(f"sort_mode {sort_mode} не из {SORT_MODES}")
    if sort_mode == SORT_RANDOM:
        kept.sort(key=lambda r: r["name"])
        random.Random("|".join(r["name"] for r in kept)).shuffle(kept)
        return
    if sort_mode == SORT_KEEP:
        key = lambda r: r["name"]
    else:
        col, sign = DENSITY[sort_mode]

        def key(r: dict) -> float:
            """Волн (или тиков) в секунду этого клипа."""
            return sign * int(r[col]) * 1000.0 / max(int(r["duration_ms"]), 1)

    kept.sort(key=lambda r: (key(r), r["name"]))



def read_sidecar(sidecar: Path) -> dict:
    """waves/wave_rate/тики из metadata готового sidecar'а."""
    payload = json.loads(sidecar.read_text(encoding="utf-8"))
    meta = payload.get("metadata") or {}
    return {"waves": int(meta.get("waves", 0)),
            "wave_rate": float(meta.get("wave_rate", 0.0)),
            "ticks": len(payload.get("actions") or [])}


def row_reason(row: dict, min_waves: int, max_waves: int,
               min_wave_rate: float = 0.0) -> str:
    """Почему этот клип не попадает в склейку (пусто / ниже порога / выше порога).

    Пороги смотрят на один клип: нарезанный клип — отдельная сцена склейки, суммы по
    кускам одного исходного файла нет.
    `min_wave_rate` — плотность клипа (волн в секунду): `min_waves` считает ЧИСЛО волн,
    и оно растёт с длиной клипа, поэтому 30-секундный почти статичный клип (`s056`:
    31.6 с, 3 волны, 0.09 волн/с) проходит порог по числу, а активный 5-секундный
    (`s034`: 5.0 с, 7 волн, 1.41 волн/с) не проходит. Порог по плотности режет
    спокойные клипы независимо от длины.
    """
    waves = int(row["waves"])
    if int(row["ticks"]) == 0:
        return "empty_script"
    if waves < min_waves:
        return f"waves {waves} < min {min_waves}"
    if max_waves > 0 and waves > max_waves:
        return f"waves {waves} > max {max_waves}"
    if min_wave_rate > 0.0:
        rate = waves * 1000.0 / max(int(row["duration_ms"]), 1)
        if rate < min_wave_rate:
            return f"waves per s {rate:.2f} < min {min_wave_rate}"
    return ""


def select(sidecars: list[Path], min_waves: int, max_waves: int,
           sort_mode: str = SORT_TICK_RATE, clips_dir: Path | None = None,
           min_wave_rate: float = 0.0) -> list[dict]:
    """Сайдкары -> строки selection.csv: отобранные по order, отброшенные без order."""
    rows = []
    for sidecar in sorted(sidecars):
        clip = (clips_dir or sidecar.parent) / (sidecar.stem + ".mp4")
        info = read_sidecar(sidecar)
        duration_ms = video_duration_ms(clip)
        row = {"order": "", "name": sidecar.stem, "clip": str(clip), "sidecar": str(sidecar),
               "waves": info["waves"], "wave_rate": info["wave_rate"],
               "tick_rate": round(info["ticks"] / (duration_ms / 1000), 3) if duration_ms else 0.0,
               "duration_ms": duration_ms, "ticks": info["ticks"],
               "status": "kept", "reason": ""}
        rows.append(row)
    for r in rows:
        reason = row_reason(r, min_waves, max_waves, min_wave_rate)
        if reason:
            r["status"], r["reason"] = "skip", reason
    kept = [r for r in rows if r["status"] == "kept"]
    order_kept(kept, sort_mode)
    for i, r in enumerate(kept, 1):
        r["order"] = i
    return kept + [r for r in rows if r["status"] != "kept"]


#: Ширина корзины окна статистики по волнам в секунду: шаг поля «Минимум волн в
#: секунду», поэтому границы корзин — те же числа, что можно ввести в порог.
RATE_STEP = 0.5


def wave_summary(rows: list[dict]) -> dict:
    """Сводка по строкам отбора для окна статистики (без порогов и сортировки).

    Пустые дорожки (0 тиков) не входят в распределения — они отсеиваются всегда.
    `waves` — [(волн, клипов)] по возрастанию числа волн; `rates` — корзины
    `RATE_STEP` волн/с `[(от, до, клипов)]` от минимальной до максимальной корзины
    (пустые корзины внутри диапазона тоже в списке, чтобы был виден провал).
    """
    usable = [r for r in rows if int(r["ticks"]) > 0]
    by_waves: dict[int, int] = {}
    rates = []
    for r in usable:
        w = int(r["waves"])
        by_waves[w] = by_waves.get(w, 0) + 1
        rates.append(w * 1000.0 / max(int(r["duration_ms"]), 1))
    buckets: list[tuple[float, float, int]] = []
    if rates:
        rates.sort()
        counts: dict[int, int] = {}
        for rate in rates:
            k = int(rate / RATE_STEP)
            counts[k] = counts.get(k, 0) + 1
        for k in range(int(rates[0] / RATE_STEP), int(rates[-1] / RATE_STEP) + 1):
            buckets.append((k * RATE_STEP, (k + 1) * RATE_STEP, counts.get(k, 0)))
    return {"total": len(rows), "empty": len(rows) - len(usable),
            "waves": sorted(by_waves.items()), "rates": buckets,
            "rate_min": rates[0] if rates else None,
            "rate_max": rates[-1] if rates else None,
            "rate_median": statistics.median(rates) if rates else None}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", default=None, help="папка клипов (configs:source_dir)")
    p.add_argument("--pattern", default="*.funscript", help="шаблон сайдкар'ов")
    p.add_argument("--min-waves", type=int, default=None, help="перекрыть configs:min_waves")
    p.add_argument("--max-waves", type=int, default=None, help="перекрыть configs:max_waves (0 = инфинитум)")
    p.add_argument("--min-wave-rate", type=float, default=None,
                   help="перекрыть configs:min_wave_rate (волн в секунду по клипу, 0 = порога нет)")
    p.add_argument("--sort", default=SORT_TICK_RATE, choices=SORT_MODES,
                   help="порядок склейки (см. order_kept)")
    p.add_argument("--clips", default=None,
                   help="папка видео, если сайдкар'ы лежат в другой папке")
    p.add_argument("--cfg", default=None)
    p.add_argument("--no-write", action="store_true", help="только посчитать и напечатать")
    a = p.parse_args()

    cfg = load_config(Path(a.cfg) if a.cfg else None)
    min_waves = int(cfg["min_waves"]) if a.min_waves is None else a.min_waves
    max_waves = int(cfg["max_waves"]) if a.max_waves is None else a.max_waves
    min_wave_rate = float(cfg["min_wave_rate"]) if a.min_wave_rate is None else a.min_wave_rate
    source = ROOT / cfg["source_dir"] if a.source is None else Path(a.source)
    sidecars = [q for q in sorted(source.glob(a.pattern)) if q.is_file()]
    if not sidecars:
        raise SystemExit(f"в {source} ({a.pattern}) сайдкар'ов нет")

    rows = select(sidecars, min_waves, max_waves, a.sort,
                  Path(a.clips) if a.clips else None, min_wave_rate)
    kept = [r for r in rows if r["status"] == "kept"]
    print(f"сайдкар'ов {len(rows)}, отобрано {len(kept)}, min_waves {min_waves}, "
          f"max_waves {max_waves if max_waves > 0 else 'inf'}, "
          f"min_wave_rate {min_wave_rate if min_wave_rate > 0.0 else 'inf'}")
    for r in kept:
        print(f"  {r['order']} {r['name']}: {r['tick_rate']} тиков/с, {r['wave_rate']} волн/с, "
              f"волн {r['waves']}, {r['ticks']} тиков, {r['duration_ms']} мс")
    for r in rows:
        if r["status"] != "kept":
            print(f"  пропуск {r['name']}: {r['reason']}")
    if kept:
        total_ms = sum(r["duration_ms"] for r in kept)
        total_waves = sum(r["waves"] for r in kept)
        total_ticks = sum(r["ticks"] for r in kept)
        print(f"суммарно {total_waves} волн, {total_ticks} тиков, {total_ms} мс, "
              f"{total_waves / (total_ms / 1000):.2f} волн/с, "
              f"{total_ticks / (total_ms / 1000):.2f} тиков/с")
    if not a.no_write:
        out = ROOT / cfg["out_dir"] / "selection.csv"
        write_rows(out, SELECTION_COLUMNS, rows)
        print(f"порядок: {out}")


if __name__ == "__main__":
    main()
