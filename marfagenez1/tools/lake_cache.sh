#!/usr/bin/env bash
# tools/lake_cache.sh — кэш сборки Lean: проверить или восстановить безопасно.
#
# Зачем (P-072): копирование laws/.lake вручную хрупко. После обрыва lake по
# таймауту следующий вызов печатал «materializing new dependency» и ЗАМЕНЯЛ
# симлинк .lake/packages пустым клоном, а .lake/build сжимался с ~646 МБ до
# ~5,8 МБ. Восстановление занимает минуту руками и легко портит чужой кэш,
# если подмена не замечена. Здесь одна команда, которая проверяет признаки
# поломки и восстанавливает их ровно так, как это делали вручную.
#
# Использование:
#   tools/lake_cache.sh check   [--root DIR]     # rc=0 здоров, rc=1 сломан
#   tools/lake_cache.sh prepare [--root DIR] [--from SRC]
#
# check смотрит три вещи, каждая из которых ломалась в P-072:
#   1. .lake/packages — симлинк на общий магазин (не пустой каталог-клон);
#   2. .lake/build существует и весит больше порога (не сжался до огрызка);
#   3. .lake/config существует (без него lake начинает с нуля).
set -u

SHARED_PACKAGES=/root/lean/medium/.lake/packages
MIN_BUILD_MB=100

root="${PWD}"
src=""
mode="${1:-check}"

shift || true
while [ $# -gt 0 ]; do
  case "$1" in
    --root) root="${2:?--root требует значение}"; shift 2 ;;
    --from) src="${2:?--from требует значение}"; shift 2 ;;
    *) echo "lake_cache: неизвестный аргумент $1" >&2; exit 2 ;;
  esac
done

lake="${root}/laws/.lake"

usage() {
  echo "usage: tools/lake_cache.sh {check|prepare} [--root DIR] [--from SRC]" >&2
  exit 2
}

size_mb() {
  # du -sm печатает «646	путь»; берём число. Отсутствующий путь — 0.
  [ -e "$1" ] || { echo 0; return; }
  du -sm "$1" 2>/dev/null | awk '{print $1}'
}

check() {
  local bad=0
  if [ ! -d "${lake}" ]; then
    echo "LAKE_CACHE_RED: нет ${lake} — сборка начнётся с нуля"
    return 1
  fi
  if [ -L "${lake}/packages" ]; then
    echo "  packages: симлинк -> $(readlink "${lake}/packages")"
  elif [ -d "${lake}/packages" ]; then
    echo "LAKE_CACHE_RED: .lake/packages — КАТАЛОГ, а не симлинк на общий магазин (P-072)"
    bad=1
  else
    echo "LAKE_CACHE_RED: .lake/packages отсутствует"
    bad=1
  fi
  local build_mb; build_mb=$(size_mb "${lake}/build")
  if [ "${build_mb}" -lt "${MIN_BUILD_MB}" ]; then
    echo "LAKE_CACHE_RED: .lake/build весит ${build_mb} МБ (< ${MIN_BUILD_MB}) — кэш сжат (P-072)"
    bad=1
  else
    echo "  build: ${build_mb} МБ"
  fi
  if [ -d "${lake}/config" ]; then
    echo "  config: есть"
  else
    echo "LAKE_CACHE_RED: .lake/config отсутствует — lake начнёт с нуля"
    bad=1
  fi
  if [ "${bad}" -ne 0 ]; then
    return 1
  fi
  echo "LAKE_CACHE_GREEN: кэш цел (${lake})"
  return 0
}

prepare() {
  if [ -z "${src}" ]; then
    echo "lake_cache: prepare требует --from DIR (дерево, откуда копировать build/config)" >&2
    exit 2
  fi
  if [ ! -d "${src}/laws/.lake/packages" ] && [ ! -L "${src}/laws/.lake/packages" ]; then
    echo "lake_cache: в ${src}/laws/.lake нет packages — копировать нечего" >&2
    exit 2
  fi
  rm -rf "${lake}"
  mkdir -p "${lake}"
  ln -s "${SHARED_PACKAGES}" "${lake}/packages"
  for part in build config; do
    if [ -e "${src}/laws/.lake/${part}" ]; then
      cp -a "${src}/laws/.lake/${part}" "${lake}/"
    fi
  done
  echo "lake_cache: восстановлено из ${src}; проверяю"
  check
}

case "${mode}" in
  check) check ;;
  prepare) prepare ;;
  *) usage ;;
esac
