#!/usr/bin/env bash
# M-TOOL-08: сп con-leche на наших теоремах (spike, НЕ гейт).
# Ищет все .olean-пути: наши + все пакеты lake + тулчейн.
set -u
SP=""
for d in /root/marfagenez/laws/.lake/build/lib/lean \
         /root/marfag

enez/laws/.lake/packages/*/.lake/build/lib/lean \
         /root/.elan/toolchains/leanprover--lean4---v4.36.0-rc2/lib/lean; do
  [ -d "$d" ] && SP="$SP --search-path=$d"
done
cd /root/con-leche
PATH=/root/.elan/bin:$PATH .lake/build/bin/con-leche --olean $SP "$@" 2>&1 | tail -6
