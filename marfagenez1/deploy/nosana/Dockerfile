# deploy/nosana/Dockerfile — ЧЕРНОВИК образа для разового job'а на Nosana Grid.
#
# Зачем: перенести один срез линии DQ7R/DQ7S (13 задач) на чужой хост, чтобы
# измерить цену и wall-clock. Сам по себе образ ничего не покупает и не публикует.
#
# Главное правило — P-147 (PROTOCOL.md): числа артефакта не имеют права зависеть
# от числа потоков BLAS. Поэтому потоки пинятся ЗДЕСЬ (ENV), а не в командной
# строке: внутри контейнера переменные видны любому процессу, включая дочерние
# python, и не теряются, если драйвер запускают из bash.
#
# Версии — те же, что локально на 2026-12-05: python 3.14.4, numpy 2.5.5,
# scipy 1.16.3. Если версия в образе окажется другой, это записывается в
# environment.json сдачи и НЕ выдаётся за воспроизведение локального числа.
#
# Сборка (контекст — корень репозитория, иначе COPY не найдёт драйвер):
#   docker build -f deploy/nosana/Dockerfile -t marfagenez-dq7:2026-12-05 .

FROM python:3.14-slim

# Пины потоков. Один поток — не оптимизация, а условие сравнимости (P-147).
ENV OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 \
    VECLIB_MAXIMUM_THREADS=1 \
    PYTHONHASHSEED=0 \
    PYTHONDONTWRITEBYTECODE=1

ARG NUMPY_VERSION=2.5.5
ARG SCIPY_VERSION=1.16.3

RUN pip install --no-cache-dir \
        "numpy==${NUMPY_VERSION}" \
        "scipy==${SCIPY_VERSION}" \
    && python -c "import numpy, scipy; print('numpy', numpy.__version__, 'scipy', scipy.__version__)"

WORKDIR /job

# Драйвер одного среза. Путь намеренно узкий: тащить в образ весь репозиторий
# (и его историю) незачем, а для доказательства работы нужен ровно драйвер.
COPY lab/workcells/experiments/results/DQ7S/run_dq7s.py /job/run_dq7s.py
COPY deploy/nosana/entrypoint.sh /job/entrypoint.sh
RUN chmod 0755 /job/entrypoint.sh

# Секретов в образе быть не должно: ни ключей, ни ссылок-токенов.
# API-ключ Nosana живёт только в переменной окружения владельца на его машине.
ENTRYPOINT ["/job/entrypoint.sh"]
